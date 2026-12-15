# 3강 실습 06 · 개발 프로젝트 관리 시스템 (2026-12-15 로컬 실행)

강의 `example/06`을 복사해 Docker 없이 로컬에서 실행했다(이 PC에 Docker 없음). 강의 원래 설명은 `README.md`.

| 부분 | 실행 | 결과 |
|---|---|---|
| backend (Node · SQLite) | `cd backend && npm install && npm start` (`.env`는 무작위 비밀값, 600) | 강의 `npm run smoke` 25개 API · 82개 확인 모두 통과 |
| MCP 서버 (Python · mcp 2.3) | `cd mcp && .venv/bin/python server.py` · **포트 8016**(이 PC는 8000이 안 됨) | 강의 `check_mcp.py`: tool 11개 모두 OK, 없는 id 오류 확인 |
| 화면 (React · Vite) | `cd frontend && npx vite --mode api --host 127.0.0.1` | admin 로그인, 대시보드·칸반·간트·문서·MCP 연결 캡처 `screenshots/` |
| 서비스 안 에이전트 | `run_service_agent.py` → `runs/service_agent.log` | 규칙 모드 → LLM 설정을 Claude haiku로(Anthropic OpenAI 호환 주소) → 현황·최저 진행률 답 정확, "다음 주 수요일"→2026-12-23, Task는 **제안만** 하고 사람이 승인해야 등록(201, createdBy agent) |
| PC Agent (MCP만) | `pc_agent.py` → `runs/pc_agent.log` | 질문 4개: 새 Task 3건, 설계 문서 API 경로 요약, Task 진행·10%, 기획 문서 만들기 — 모두 화면에 반영(`screenshots/kanban_after_agents.png`, `docs.png`) |

바꾼 것과 이유
- OpenRouter 키 만료 → LLM은 Claude haiku(`claude-haiku-5-5`). 서비스 안 에이전트는 화면/API의 LLM 설정에 provider anthropic, baseUrl `https://api.anthropic.com/v1`, temperature 1(haiku는 기본값 외 거부). 키는 프로젝트 `.env`에서 읽어 backend DB에 암호화 저장, 출력 안 함.
- CORS: 화면을 127.0.0.1:5173으로 열어 `CORS_ORIGIN`에 추가.
- Qdrant 없음 → `search_docs`는 키워드 검색으로 대체. PC Agent가 API 문서를 찾는 데 search_docs를 7번 바꿔 불렀다(의미 검색이면 한 번에 찾았을 것). 실습 08의 한국어 BM25 문제와 같은 교훈.

알게 된 것
- 서비스 안 에이전트는 등록을 "제안"으로만 돌려주고 사람이 승인 → Afterbell의 "계산은 서버, 승인은 사람"과 같은 구조.
- PC Agent는 DB를 직접 보지 않고 backend 권한 검사를 거치는 MCP tool만 쓴다 → Afterbell의 "Agent는 MCP로만 조회"와 같은 구조.

Claude Code 세션 연결(강의의 마지막 단계): 이 저장소 `.mcp.json`에 `http://127.0.0.1:8016/mcp`를 넣으면 되지만, 세션을 다시 시작해야 해서 대신 같은 tool을 쓰는 `pc_agent.py`로 확인했다.
