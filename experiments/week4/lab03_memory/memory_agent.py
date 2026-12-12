"""4강 실습 03 · 메모리 구현하기.

create_agent 하나에 세 가지 메모리와 Scratchpad를 붙인다.

- 단기 메모리: checkpointer(SqliteSaver, mem.db). thread_id 하나가 대화 하나다. 다시 켜도 남는다.
- 장기 메모리: store(SqliteStore + 로컬 임베딩, mem.db). 대화(thread)를 넘어 remember/recall 도구로 쓰고 찾는다.
- 요약: SummarizationMiddleware. 대화가 길어지면 앞부분을 요약으로 바꾼다.
- Scratchpad: NOTES.md(목표·결정·남은 일·주의). 요약에 묻히면 안 되는 사실을 따로 적고 매번 다시 읽는다.

슬라이드 예제와 다른 점
- 슬라이드는 InMemoryStore라 다시 켜면 장기 메모리가 사라진다. 여기서는 SqliteStore에 저장한다.
- 슬라이드는 key가 fact[:20]이라 앞 20자가 같은 기억이 덮어써진다. 여기서는 uuid를 key로 쓴다.
- 임베딩은 API를 부르지 않는 로컬 모델(intfloat/multilingual-e5-small)을 쓴다.
- 모델: 기본은 Claude Code 헤드리스(`claude -p --model haiku`, 구독 사용, API 키 불필요). LAB03_LLM=api 면 .env의 CLAUDE_API_KEY로 claude-haiku-5-5.
"""

from __future__ import annotations

import os
import sqlite3
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from langchain.tools import ToolRuntime, tool

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]  # 프로젝트 루트 (fde/)
DB_PATH = Path(os.environ.get("LAB03_DB", HERE / "mem.db"))
NOTES_PATH = Path(os.environ.get("LAB03_NOTES", HERE / "NOTES.md"))
NOTES_LIMIT = 1200  # Scratchpad 크기 상한(글자). 넘으면 정리하라고 돌려보낸다.
MODEL = "claude-haiku-5-5"
EMBED_MODEL = "intfloat/multilingual-e5-small"
EMBED_DIMS = 384
USER_NS = ("user", "u1")  # 장기 메모리 namespace: 사용자(또는 주제)별로 나눈다.

NOTES_TEMPLATE = """# NOTES

## 목표
-

## 결정
-

## 남은 일
-

## 주의
-
"""

SYSTEM_PROMPT = """너는 서버 장애 진단을 돕는 에이전트다. 한국어로 짧게 답한다.

메모리 사용 규칙:
- 사용자가 "기억해", 앞으로도 쓸 사실(서버 이름, 규칙, 선호, 장애 원인)을 말하면 remember로 장기 메모리에 저장한다.
- 이 대화에 없는 과거 정보가 필요하면 recall로 찾아본다. 찾은 기억에는 저장 시각이 있으니 최신 기록을 우선한다.
- 사용자가 금지·주의 사항("~하면 안 돼", "절대 ~ 금지")을 말하면, 그 자리에서 add_caution으로 NOTES.md의 "주의" 칸에 바로 적는다(remember로 장기 메모리에도 저장한다).
- "주의" 항목은 사용자가 명시적으로 풀어 주기 전까지 지우지 않는다. 풀어 달라고 하면 write_notes의 removed_cautions에 그 항목을 적는다.
- 작업의 목표·결정·남은 일이 바뀌면 read_notes로 먼저 읽고, 기존 "주의" 항목을 그대로 둔 채 write_notes로 NOTES.md 전체를 새로 쓴다. 끝난 일은 지운다.
- 작업 요청(특히 서버·DB를 바꾸는 요청)에 답하기 전에 read_notes로 NOTES.md를 확인한다. "주의"에 적힌 금지 사항은 반드시 지키고, 거절할 때는 그 항목을 이유로 든다.
"""


def caution_items(text: str) -> list[str]:
    """NOTES.md 글에서 '## 주의' 칸의 항목들을 뽑는다(빈 '-' 줄은 뺀다)."""
    items, inside = [], False
    for line in text.splitlines():
        if line.startswith("## "):
            inside = line.strip() == "## 주의"
            continue
        item = line.strip().lstrip("-").strip()
        if inside and item:
            items.append(item)
    return items


# ---------- 임베딩 (로컬, API 호출 없음) ----------

@lru_cache(maxsize=1)
def _embedder():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(EMBED_MODEL, device="cpu")


def embed_texts(texts: list[str]) -> list[list[float]]:
    # e5 계열은 앞에 "query: " 를 붙여야 성능이 난다. 기억과 질문을 같은 방식으로 넣는다.
    vecs = _embedder().encode([f"query: {t}" for t in texts], normalize_embeddings=True)
    return vecs.tolist()


# ---------- 저장소 ----------

def open_store(path: str | Path):
    """장기 메모리 저장소. SqliteStore는 자동 커밋 연결(isolation_level=None)이 필요해 연결을 따로 연다."""
    from langgraph.store.sqlite import SqliteStore

    conn = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
    store = SqliteStore(conn, index={"dims": EMBED_DIMS, "embed": embed_texts, "fields": ["fact"]})
    store.setup()
    return store


def open_checkpointer(conn: sqlite3.Connection):
    from langgraph.checkpoint.sqlite import SqliteSaver

    saver = SqliteSaver(conn)
    saver.setup()
    return saver


# ---------- 도구 ----------

def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _make_tools():
    @tool
    def remember(fact: str, runtime: ToolRuntime) -> str:
        """오래 기억할 내용을 장기 메모리에 저장한다. 한 번에 사실 하나만 넣는다."""
        runtime.store.put(USER_NS, str(uuid.uuid4()), {"fact": fact, "saved_at": _now()})
        return "기억했어요"

    @tool
    def recall(query: str, runtime: ToolRuntime) -> list[dict]:
        """장기 메모리에서 질문과 관련된 기억을 찾는다(의미 검색, 최대 5개)."""
        items = runtime.store.search(USER_NS, query=query, limit=5)
        return [
            {"fact": it.value["fact"], "saved_at": it.value.get("saved_at"), "score": round(it.score or 0, 3)}
            for it in items
        ]

    @tool
    def read_notes() -> str:
        """Scratchpad(NOTES.md)를 읽는다."""
        return NOTES_PATH.read_text(encoding="utf-8") if NOTES_PATH.exists() else NOTES_TEMPLATE

    def _current() -> str:
        return NOTES_PATH.read_text(encoding="utf-8") if NOTES_PATH.exists() else NOTES_TEMPLATE

    @tool
    def add_caution(item: str) -> str:
        """NOTES.md의 '## 주의' 칸에 금지·주의 사항 한 줄을 덧붙인다. 나머지 칸은 건드리지 않는다."""
        item = item.strip().lstrip("-").strip()
        text = _current()
        if item in caution_items(text):
            return "이미 주의에 있습니다"
        lines, out, inside, added = text.splitlines(), [], False, False
        for line in lines:
            if line.startswith("## "):
                if inside and not added:
                    out.append(f"- {item}")
                    added = True
                inside = line.strip() == "## 주의"
            if inside and line.strip() == "-":
                continue  # 빈 자리표시 줄은 지운다
            out.append(line)
        if not added:
            out.append(f"- {item}")
        new = "\n".join(out).rstrip() + "\n"
        if len(new) > NOTES_LIMIT:
            return f"저장 안 함: 상한 {NOTES_LIMIT}자를 넘습니다. 먼저 끝난 항목을 지우세요."
        NOTES_PATH.write_text(new, encoding="utf-8")
        return f"주의에 추가: {item}"

    @tool
    def write_notes(content: str, removed_cautions: list[str] | None = None) -> str:
        """Scratchpad(NOTES.md) 전체를 새로 쓴다. '## 목표/## 결정/## 남은 일/## 주의' 네 칸을 유지하고 끝난 일은 지운다.
        기존 '주의' 항목은 그대로 옮겨 적어야 한다. 사용자가 풀어 준 주의만 removed_cautions에 넣어 뺄 수 있다."""
        missing = [h for h in ("## 목표", "## 결정", "## 남은 일", "## 주의") if h not in content]
        if missing:
            return f"저장 안 함: {', '.join(missing)} 칸이 없습니다. 네 칸을 모두 넣어 다시 쓰세요."
        if len(content) > NOTES_LIMIT:
            return f"저장 안 함: {len(content)}자로 상한 {NOTES_LIMIT}자를 넘었습니다. 끝난 항목을 지우고 줄여서 다시 쓰세요."
        allowed = {r.strip().lstrip("-").strip() for r in (removed_cautions or [])}
        kept = set(caution_items(content))
        dropped = [c for c in caution_items(_current()) if c not in kept and c not in allowed]
        if dropped:
            return ("저장 안 함: 기존 '주의' 항목이 빠졌습니다. 그대로 다시 넣어 쓰세요: "
                    + " / ".join(dropped))
        NOTES_PATH.write_text(content, encoding="utf-8")
        return "NOTES.md 저장"

    return [remember, recall, read_notes, add_caution, write_notes]


# ---------- 에이전트 ----------

def make_llm():
    """LAB03_LLM=headless(기본): Claude Code `claude -p`(구독, API 키 불필요). LAB03_LLM=api: .env의 API 키."""
    if os.environ.get("LAB03_LLM", "headless") == "headless":
        from headless_llm import HeadlessClaude

        return HeadlessClaude(model="haiku")

    from langchain_anthropic import ChatAnthropic

    load_dotenv(ROOT / ".env")
    key = os.environ.get("CLAUDE_API_KEY")
    if not key:
        raise RuntimeError("프로젝트 루트 .env에 CLAUDE_API_KEY가 없습니다.")
    return ChatAnthropic(model=MODEL, api_key=key, max_tokens=1024, temperature=0)


def build_agent(summary_trigger=("tokens", 4000), keep_messages: int = 6):
    """summary_trigger: ("tokens", N) 또는 ("messages", N). 이 값을 넘으면 앞부분을 요약한다."""
    """에이전트와 DB 연결을 돌려준다. 같은 mem.db로 다시 만들면 단기·장기 메모리가 이어진다."""
    from langchain.agents import create_agent
    from langchain.agents.middleware import SummarizationMiddleware

    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    llm = make_llm()
    agent = create_agent(
        model=llm,
        tools=_make_tools(),
        system_prompt=SYSTEM_PROMPT,
        checkpointer=open_checkpointer(conn),
        store=open_store(DB_PATH),
        middleware=[
            SummarizationMiddleware(
                model=llm,
                trigger=summary_trigger,
                keep=("messages", keep_messages),
            )
        ],
    )
    return agent, conn


def ask(agent, thread_id: str, text: str) -> str:
    out = agent.invoke(
        {"messages": [{"role": "user", "content": text}]},
        {"configurable": {"thread_id": thread_id}},
    )
    return out["messages"][-1].text
