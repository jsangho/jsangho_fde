"""
실습 06 · 프로젝트 관리 시스템 · MCP 서버 (mcp 2.x · MCPServer)

mcp 1.x 의 FastMCP 가 2.x 에서 MCPServer 로 이름이 바뀜 (사용법은 거의 같음)
  1.x: from mcp.server.fastmcp import FastMCP ; FastMCP("pm", host=..., port=...)
  2.x: from mcp.server.mcpserver import MCPServer ; MCPServer("pm") → host · port 는 run() 에서

backend REST API를 MCP tool로 감싼다. DB를 직접 읽지 않고 API만 호출한다.
Claude Desktop · Claude Code · ChatGPT 등 PC Agent가 이 서버에 붙어 프로젝트 · Task · 문서를 다룬다.

실행 (backend가 켜져 있어야 함):
    python server.py
접속 주소:
    http://localhost:8000/mcp   (Streamable HTTP)

인증:
    backend .env 의 MCP_TOKEN 을 이 폴더 .env 에도 같은 값으로 넣는다.
    이 토큰으로 등록한 Task는 createdBy = agent · isNew = true (칸반에 'NEW · Agent' 표시)

문서 검색 (Qdrant):
    QDRANT_URL 이 있으면 search_docs 가 Qdrant 하이브리드 검색(의미 + BM25)을 쓴다 (실습 08과 같은 방식)
    Qdrant 는 원격(Qdrant Cloud) 또는 로컬(Docker · http://localhost:6333) 어느 쪽이든 가능
    문서를 넣거나 고친 뒤 index_docs 로 Qdrant 에 다시 저장
"""
import os
import uuid
from typing import Literal

import httpx
from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError  # 예상한 오류 → 메시지를 Agent에게 그대로 전달
from qdrant_client import AsyncQdrantClient, models

load_dotenv()  # 같은 폴더의 .env (토큰을 코드에 쓰지 않음)

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:4000/api").rstrip("/")
MCP_TOKEN = os.environ.get("MCP_TOKEN", "")
HOST = os.environ.get("MCP_HOST", "127.0.0.1")
PORT = int(os.environ.get("MCP_PORT", "8000"))

QDRANT_URL = os.environ.get("QDRANT_URL", "")                # 원격 Qdrant Cloud 주소 또는 http://localhost:6333
QDRANT_API_KEY = os.environ.get("QDRANT_API_KEY") or None    # 로컬 Docker 는 키 없음
QDRANT_COLLECTION = os.environ.get("QDRANT_COLLECTION", "pm_docs")
OPENROUTER_KEY = os.environ.get("OPENROUTER_KEY", "")        # dense 임베딩 (text-embedding-3-small)

mcp = MCPServer(
    "pm",
    title="프로젝트 관리",
    instructions="개발 프로젝트 관리 시스템. 프로젝트 · Task · 기획/설계 문서를 다룬다. project_id 를 모르면 list_projects 를 먼저 호출한다.",
)

STATUS_LB = {"todo": "대기", "doing": "진행", "review": "검토", "done": "완료"}


# ──────────────────────────────────────────────
# backend API 호출
# ──────────────────────────────────────────────
async def api(method: str, path: str, *, params: dict | None = None, json: dict | None = None):
    """backend REST API 호출 · 오류면 backend가 준 message로 ToolError

    2.x: ToolError 가 아닌 예외는 메시지가 숨겨지고 "Error executing tool" 만 전달됨
    """
    if not MCP_TOKEN:
        raise ToolError("MCP_TOKEN이 없습니다. mcp/.env 에 backend 와 같은 MCP_TOKEN 을 넣으세요.")
    try:
        async with httpx.AsyncClient(base_url=BACKEND_URL, timeout=10) as client:
            res = await client.request(method, path, params=params, json=json,
                                       headers={"Authorization": f"Bearer {MCP_TOKEN}"})
    except httpx.ConnectError:
        raise ToolError(f"backend 에 연결할 수 없습니다: {BACKEND_URL}")
    data = res.json() if res.content else None
    if res.is_error:
        raise ToolError((data or {}).get("message", f"요청 실패 ({res.status_code})"))
    return data


def task_view(t: dict) -> dict:
    """LLM이 읽기 쉬운 Task 모양"""
    return {
        "id": t["id"], "projectId": t["projectId"], "title": t["title"], "description": t["description"],
        "status": STATUS_LB.get(t["status"], t["status"]), "progress": t["progress"],
        "createdBy": t["createdBy"], "isNew": t["isNew"],
    }


# ──────────────────────────────────────────────
# Qdrant 문서 검색 (dense 임베딩 + BM25 · 하이브리드)
# ──────────────────────────────────────────────
_qdrant: AsyncQdrantClient | None = None
_bm25 = None


def qdrant() -> AsyncQdrantClient:
    global _qdrant
    if not QDRANT_URL:
        raise ToolError("QDRANT_URL 이 없습니다. mcp/.env 에 Qdrant 주소를 넣으세요.")
    if _qdrant is None:
        _qdrant = AsyncQdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY, check_compatibility=False)
    return _qdrant


def sparse(texts: list[str]) -> list[models.SparseVector]:
    """BM25 sparse 벡터 (fastembed · 처음 한 번 모델 다운로드)"""
    global _bm25
    if _bm25 is None:
        from fastembed import SparseTextEmbedding
        _bm25 = SparseTextEmbedding(model_name="Qdrant/bm25")
    return [models.SparseVector(indices=e.indices.tolist(), values=e.values.tolist()) for e in _bm25.embed(texts)]


async def dense(texts: list[str]) -> list[list[float]]:
    """OpenRouter 임베딩 (text-embedding-3-small · 1536차원)"""
    if not OPENROUTER_KEY:
        raise ToolError("OPENROUTER_KEY 가 없습니다. mcp/.env 에 넣으세요.")
    async with httpx.AsyncClient(timeout=60) as client:
        res = await client.post("https://openrouter.ai/api/v1/embeddings",
                                headers={"Authorization": f"Bearer {OPENROUTER_KEY}"},
                                json={"model": "openai/text-embedding-3-small", "input": texts})
    if res.is_error:
        raise ToolError(f"임베딩 실패 ({res.status_code})")
    return [d["embedding"] for d in res.json()["data"]]


async def ensure_collection() -> None:
    """컬렉션이 없으면 만들기 · dense(1536 · 코사인) + sparse(BM25 · IDF)"""
    q = qdrant()
    if not await q.collection_exists(QDRANT_COLLECTION):
        await q.create_collection(
            QDRANT_COLLECTION,
            vectors_config={"dense": models.VectorParams(size=1536, distance=models.Distance.COSINE)},
            sparse_vectors_config={"sparse": models.SparseVectorParams(modifier=models.Modifier.IDF)},
        )
        await q.create_payload_index(QDRANT_COLLECTION, "projectId", models.PayloadSchemaType.KEYWORD)


def chunks(text: str, size: int = 800) -> list[str]:
    """빈 줄(문단) 단위로 묶어서 size 글자 안쪽으로 자르기"""
    out, cur = [], ""
    for para in text.split("\n\n"):
        if cur and len(cur) + len(para) > size:
            out.append(cur.strip())
            cur = ""
        cur += para + "\n\n"
    if cur.strip():
        out.append(cur.strip())
    return out


# ──────────────────────────────────────────────
# tool · API_SPEC.md 5장 (MCP tool ↔ API 연결)
# ──────────────────────────────────────────────
@mcp.tool()
async def list_projects() -> list[dict]:
    """프로젝트 목록. id · 이름 · 상태 · 진행률(0~1) · Task 수. 다른 tool에 넣을 project_id를 찾을 때 먼저 사용."""
    ps = await api("GET", "/projects")
    return [{"id": p["id"], "name": p["name"], "status": p["status"], "progress": p["progress"],
             "taskCount": p["taskCount"], "description": p["description"]} for p in ps]


@mcp.tool()
async def create_project(name: str, description: str = "", start_date: str | None = None) -> dict:
    """새 프로젝트 등록. 대기 상태 · 진행률 0으로 만들어지고 빈 문서 폴더(기획 · 설계)가 생긴다. start_date: YYYY-MM-DD (없으면 오늘)."""
    body = {"name": name, "description": description, **({"startDate": start_date} if start_date else {})}
    p = await api("POST", "/projects", json=body)
    return {"id": p["id"], "name": p["name"], "status": p["status"], "progress": p["progress"],
            "description": p["description"], "startDate": p.get("startDate")}


@mcp.tool()
async def list_tasks(project_id: str) -> list[dict]:
    """프로젝트의 Task 목록 (상태 · 진행률). update_task에 넣을 Task id를 찾을 때 사용."""
    return [task_view(t) for t in await api("GET", f"/projects/{project_id}/tasks")]


@mcp.tool()
async def get_new_tasks() -> list[dict]:
    """새로 올라온 Task 읽기. Agent가 등록하고 아직 아무도 칸반에서 옮기지 않은 Task (isNew)."""
    return [task_view(t) for t in await api("GET", "/tasks/new")]


@mcp.tool()
async def search_docs(query: str, project_id: str | None = None) -> list[dict]:
    """기획/설계 md 문서 검색. 의미가 비슷한 문서 부분을 찾아 준다 (Qdrant 하이브리드 검색 · 의미 + 키워드).
    project_id를 주면 그 프로젝트만. 결과의 folder · name을 read_doc에 넣으면 전체 내용."""
    if not QDRANT_URL:  # Qdrant 미설정 → backend 키워드 검색
        params = {"q": query, **({"projectId": project_id} if project_id else {})}
        return await api("GET", "/docs/search", params=params)
    q = qdrant()
    if not await q.collection_exists(QDRANT_COLLECTION):
        raise ToolError("Qdrant 에 저장된 문서가 없습니다. index_docs 를 먼저 실행하세요.")
    flt = models.Filter(must=[models.FieldCondition(key="projectId", match=models.MatchValue(value=project_id))]) if project_id else None
    vec, sp = (await dense([query]))[0], sparse([query])[0]
    res = await q.query_points(
        QDRANT_COLLECTION,
        prefetch=[models.Prefetch(query=vec, using="dense", limit=10, filter=flt),
                  models.Prefetch(query=sp, using="sparse", limit=10, filter=flt)],
        query=models.FusionQuery(fusion=models.Fusion.RRF),  # 두 검색 순위 합치기
        limit=5, with_payload=True,
    )
    return [{"projectId": p.payload["projectId"], "folder": p.payload["folder"], "name": p.payload["name"],
             "snippet": p.payload["text"][:300], "score": round(p.score, 3)} for p in res.points]


@mcp.tool()
async def index_docs(project_id: str | None = None) -> dict:
    """기획/설계 md 문서를 Qdrant 에 저장 (임베딩). 문서를 새로 쓰거나 고친 뒤 실행. project_id를 안 주면 전체 프로젝트."""
    q = qdrant()
    await ensure_collection()
    pids = [project_id] if project_id else [p["id"] for p in await api("GET", "/projects")]
    total = 0
    for pid in pids:
        items = [(g["folder"], f["name"], i, c)
                 for g in await api("GET", f"/projects/{pid}/docs")
                 for f in g["files"]
                 for i, c in enumerate(chunks(f["content"]))]
        # 이 프로젝트의 예전 내용 지우고 다시 저장
        await q.delete(QDRANT_COLLECTION, points_selector=models.FilterSelector(filter=models.Filter(
            must=[models.FieldCondition(key="projectId", match=models.MatchValue(value=pid))])))
        if not items:
            continue
        texts = [f"{folder}/{name}\n{c}" for folder, name, _, c in items]
        vecs, sps = await dense(texts), sparse(texts)
        await q.upsert(QDRANT_COLLECTION, points=[
            models.PointStruct(
                id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"{pid}/{folder}/{name}/{i}")),
                vector={"dense": v, "sparse": s},
                payload={"projectId": pid, "folder": folder, "name": name, "chunk": i, "text": c},
            )
            for (folder, name, i, c), v, s in zip(items, vecs, sps)
        ])
        total += len(items)
    return {"collection": QDRANT_COLLECTION, "projects": len(pids), "chunks": total}


@mcp.tool()
async def read_doc(project_id: str, folder: str, name: str) -> str:
    """md 문서 하나의 전체 내용. search_docs로 찾은 folder · name을 넣는다. 예: folder='설계', name='API.md'"""
    for g in await api("GET", f"/projects/{project_id}/docs"):
        if g["folder"] == folder:
            for f in g["files"]:
                if f["name"] == name:
                    return f["content"]
    raise ToolError(f"문서를 찾을 수 없습니다: {folder}/{name}")


async def find_doc(project_id: str, folder: str, name: str) -> str | None:
    """문서 내용 · 없으면 None"""
    for g in await api("GET", f"/projects/{project_id}/docs"):
        if g["folder"] == folder:
            for f in g["files"]:
                if f["name"] == name:
                    return f["content"]
    return None


async def save_doc(project_id: str, folder: str, name: str, content: str) -> dict:
    """문서 저장 + Qdrant 다시 저장 (설정돼 있으면)"""
    await api("PUT", f"/projects/{project_id}/docs", json={"folder": folder, "name": name, "content": content})
    result = {"projectId": project_id, "folder": folder, "name": name, "length": len(content)}
    if QDRANT_URL:
        try:
            result["indexedChunks"] = (await index_docs(project_id))["chunks"]
        except ToolError as e:
            result["indexError"] = str(e)
    return result


@mcp.tool()
async def create_doc(project_id: str, folder: str, name: str, content: str) -> dict:
    """새 기획/설계 md 문서 만들기. folder 예: '기획' · '설계' (없으면 새 폴더). name 예: '로그인.md'. 이미 있으면 update_doc 사용."""
    if not name.endswith(".md"):
        name += ".md"
    if await find_doc(project_id, folder, name) is not None:
        raise ToolError(f"이미 있는 문서입니다: {folder}/{name} · 고치려면 update_doc 를 쓰세요.")
    return {**await save_doc(project_id, folder, name, content), "created": True}


@mcp.tool()
async def update_doc(project_id: str, folder: str, name: str, content: str) -> dict:
    """기존 md 문서 내용 바꾸기 (전체 덮어쓰기). 먼저 read_doc으로 읽고 고친 전체 내용을 content에 넣는다."""
    if await find_doc(project_id, folder, name) is None:
        raise ToolError(f"문서를 찾을 수 없습니다: {folder}/{name} · 새로 만들려면 create_doc 를 쓰세요.")
    return {**await save_doc(project_id, folder, name, content), "updated": True}


@mcp.tool()
async def create_task(project_id: str, title: str, description: str = "", duration_days: int = 3) -> dict:
    """Task 등록. 대기 상태로 만들어지고 칸반보드에 'NEW · Agent'로 표시된다. 마감 같은 정보는 description에 적는다."""
    t = await api("POST", "/tasks", json={
        "projectId": project_id, "title": title, "description": description, "duration": max(1, duration_days),
    })
    return task_view(t)


@mcp.tool()
async def update_task(
    task_id: str,
    status: Literal["todo", "doing", "review", "done"] | None = None,
    progress: float | None = None,
) -> dict:
    """Task 상태 변경. status: todo(대기) · doing(진행) · review(검토) · done(완료). progress: 0~1."""
    body = {}
    if status is not None:
        body["status"] = status
    if progress is not None:
        body["progress"] = min(1.0, max(0.0, progress))
    if not body:
        raise ToolError("status 또는 progress 중 하나는 넣어야 합니다.")
    return task_view(await api("PATCH", f"/tasks/{task_id}", json=body))


if __name__ == "__main__":
    print(f"MCP 서버 시작: http://localhost:{PORT}/mcp  (backend: {BACKEND_URL} · Qdrant: {'사용' if QDRANT_URL else '미설정 → 키워드 검색'})")
    mcp.run(transport="streamable-http", host=HOST, port=PORT)
