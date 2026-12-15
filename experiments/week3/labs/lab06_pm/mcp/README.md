# 실습 06 · 프로젝트 관리 시스템 · MCP 서버

backend REST API를 MCP tool로 감싼 서버. Python · `mcp` 2.x (`MCPServer` · 1.x 의 FastMCP)

- DB를 직접 읽지 않음 → backend API만 호출 (권한 · 검사는 backend가 처리)
- 주소: `http://localhost:8000/mcp` (Streamable HTTP)
- Python 3.10 이상

## 실행

1. backend 먼저 실행 (`../backend` · `npm run dev`)
2. 설치

```powershell
.\setup.ps1
```

- macOS · Linux: `bash setup.sh`
- `.env` 를 만들고 backend `.env` 의 `MCP_TOKEN` 을 복사함 (두 값이 같아야 함)

3. 실행

```powershell
.\.venv\Scripts\Activate.ps1
python server.py
```

4. 점검 (LLM 없이 tool 직접 호출)

```powershell
python check_mcp.py
```

- `create_task` 로 Task가 하나 만들어짐 → 정리는 backend `npm run reset`

## 환경 변수 (`.env`)

| 이름 | 기본값 | 설명 |
|---|---|---|
| `BACKEND_URL` | `http://localhost:4000/api` | backend API 주소 |
| `MCP_TOKEN` | (없음) | backend `.env` 의 `MCP_TOKEN` 과 같은 값 |
| `MCP_HOST` | `127.0.0.1` | 접속 허용 주소 · Docker 에서는 `0.0.0.0` |
| `MCP_PORT` | `8000` | 포트 · 바꾸면 backend `.env` 의 `MCP_URL` 도 함께 |
| `QDRANT_URL` | (없음) | Qdrant 주소 · 원격 Qdrant Cloud 또는 로컬 Docker `http://localhost:6333` · 비우면 키워드 검색 |
| `QDRANT_API_KEY` | (없음) | Qdrant Cloud API Key · 로컬 Docker 는 비워두기 |
| `QDRANT_COLLECTION` | `pm_docs` | 문서를 저장할 컬렉션 |
| `OPENROUTER_KEY` | (없음) | 문서 임베딩 (text-embedding-3-small) |

- 실습 05 서버도 8000 포트를 씀 → 동시에 켜려면 한쪽 `MCP_PORT` 를 바꾸기

## tool (11개)

| tool | 하는 일 | 호출 API |
|---|---|---|
| `list_projects` | 프로젝트 목록 · 진행률 | GET `/projects` |
| `create_project` | 새 프로젝트 등록 (대기 · 빈 문서 폴더 생성) | POST `/projects` |
| `list_tasks` | 프로젝트의 Task 목록 | GET `/projects/:id/tasks` |
| `get_new_tasks` | 새로 올라온 Task (Agent 등록 · 미확인) | GET `/tasks/new` |
| `search_docs` | 기획/설계 문서 검색 · Qdrant 하이브리드(의미 + BM25) · Qdrant 미설정 시 키워드 | Qdrant · (GET `/docs/search`) |
| `index_docs` | 문서를 Qdrant 에 저장 (문서 추가 · 수정 후 실행) | GET `/projects/:id/docs` → Qdrant |
| `read_doc` | 문서 하나 전체 읽기 | GET `/projects/:id/docs` |
| `create_doc` | 새 md 문서 만들기 · Qdrant 다시 저장 | PUT `/projects/:id/docs` |
| `update_doc` | 기존 md 문서 고치기 (전체 덮어쓰기) · Qdrant 다시 저장 | PUT `/projects/:id/docs` |
| `create_task` | Task 등록 → 칸반 `NEW · Agent` | POST `/tasks` |
| `update_task` | Task 상태 · 진행률 변경 | PATCH `/tasks/:id` |

- `MCP_TOKEN` 으로 등록한 Task = `createdBy: agent` · `isNew: true`
- backend 오류(없는 Task · 잘못된 값)는 MCP tool 오류로 그대로 전달

## PC Agent 연결

### Claude Code

```bash
claude mcp add --transport http pm http://localhost:8000/mcp
```

### Claude Desktop

- `claude_desktop_config.json` 에 추가 (HTTP 서버를 `mcp-remote` 로 연결 · Node.js 필요)

```json
{
  "mcpServers": {
    "pm": {
      "command": "npx",
      "args": ["mcp-remote", "http://localhost:8000/mcp"]
    }
  }
}
```

### ChatGPT

- 설정 → 커넥터 → 사용자 지정 커넥터 추가
- ChatGPT는 인터넷에서 접근 가능한 HTTPS 주소가 필요 → 로컬 서버는 터널(ngrok 등)로 공개해야 함
- 공개 시 인증 없이 열리므로 실습용으로만 사용

## Docker

```bash
docker build -t pm-mcp .
docker run -p 8000:8000 -e BACKEND_URL=http://host.docker.internal:4000/api -e MCP_TOKEN=<backend 와 같은 값> pm-mcp
```

## 참고 · `mcp` 1.x → 2.x 바뀐 점

- 이 예제는 `mcp>=2.3,<3` 기준 (실습 05 는 1.x 의 FastMCP)

| 항목 | 1.x | 2.x |
|---|---|---|
| 서버 클래스 | `from mcp.server.fastmcp import FastMCP` | `from mcp.server.mcpserver import MCPServer` |
| 주소 · 포트 | `FastMCP("pm", host=..., port=...)` | `MCPServer("pm")` → `run(..., host=..., port=...)` |
| tool 등록 | `@mcp.tool()` | 같음 |
| tool 오류 | 아무 예외나 메시지 전달 | `ToolError` 만 메시지 전달 · 나머지는 `Error executing tool` 로 숨김 |
| 클라이언트 | `streamablehttp_client` + `ClientSession` | `async with Client(url) as client` |
| 결과 필드 | `result.isError` | `result.is_error` · `result.structured_content` |

## 문서 검색 (Qdrant)

- `QDRANT_URL` 이 있으면 `search_docs` 가 Qdrant 하이브리드 검색 사용 (실습 08과 같은 방식)
  - dense: OpenRouter `text-embedding-3-small` (1536차원 · 코사인)
  - sparse: BM25 (`fastembed` · `Qdrant/bm25`)
  - 두 결과를 RRF로 합침
- Qdrant 는 **원격(Qdrant Cloud)** 또는 **로컬(Docker)** 어느 쪽이든 가능
  - 로컬: `docker run -p 6333:6333 qdrant/qdrant` → `QDRANT_URL=http://localhost:6333`
- 처음 한 번, 그리고 문서를 고친 뒤 `index_docs` 실행 → 프로젝트별로 지우고 다시 저장
