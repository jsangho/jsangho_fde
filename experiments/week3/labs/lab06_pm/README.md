# 실습 06 · 개발 프로젝트 관리 시스템

```
frontend (React · nginx)  ──/api──▶  backend (Node.js · SQLite)  ◀──  mcp (Python · MCP 서버)  ◀──  Claude · GPT 등 PC Agent
     :8080                              :4000/api                        :8000/mcp
```

| 폴더 | 내용 | 설명 |
|---|---|---|
| [frontend](frontend/README.md) | React (Vite) · 화면 10개 | 목 데이터로 단독 실행 가능 |
| [backend](backend/README.md) | Node.js · Express · SQLite | REST API 25개 · 서비스 내 에이전트 |
| [mcp](mcp/README.md) | Python · `mcp` 2.x | backend API를 MCP tool 11개로 감쌈 · Qdrant 문서 검색 |
| [API_SPEC.md](API_SPEC.md) | API 명세서 | |

## Docker로 한 번에 실행

Docker Desktop 필요

1. 비밀값 준비

```bash
cp .env.example .env
```

- `.env` 의 `JWT_SECRET` · `APP_SECRET` · `MCP_TOKEN` 에 긴 임의 문자열 입력
  ```bash
  node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"
  ```
- 문서 검색에 Qdrant를 쓰려면 `QDRANT_URL` · `QDRANT_API_KEY` · `OPENROUTER_KEY` 도 입력 (비우면 키워드 검색)

2. 실행

```bash
docker compose up -d --build
```

| 주소 | 내용 |
|---|---|
| http://localhost:8080 | 화면 (admin / admin1234) |
| http://localhost:4000/api | backend API |
| http://localhost:8000/mcp | MCP 서버 (PC Agent 연결) |

3. 확인 · 종료

```bash
docker compose ps
```

```bash
docker compose logs -f backend
```

```bash
docker compose down
```

- DB(SQLite)는 `pm-data` 볼륨에 저장 → `down` 해도 유지
- DB까지 지우고 처음 상태로: `docker compose down -v`
- 코드를 고친 뒤: `docker compose up -d --build`

### 컨테이너 구성

| 서비스 | 이미지 | 하는 일 |
|---|---|---|
| `frontend` | node 로 빌드 → nginx | 화면 제공 · `/api` 요청을 backend 로 전달 (CORS 불필요) |
| `backend` | node:22-alpine | API · SQLite (`/app/data` 볼륨) · 상태 확인(`/api/health`) |
| `mcp` | python:3.13-slim | MCP 서버 · backend 를 `http://backend:4000/api` 로 호출 · BM25 모델 이미지에 포함 |

- 컨테이너끼리는 서비스 이름으로 접속 (`backend`, `mcp`)
- `mcp` · `frontend` 는 backend 가 준비(healthy)된 뒤 시작

### 포트가 이미 쓰이는 경우

- `.env` 에서 `FRONTEND_PORT` · `BACKEND_PORT` · `MCP_PORT` 변경
- 예: 실습 05 MCP 서버가 8000 을 쓰고 있으면 `MCP_PORT=8010` → PC Agent 연결 주소도 `http://localhost:8010/mcp`

## Docker 없이 실행 (개발용)

| 순서 | 폴더 | 명령 |
|---|---|---|
| 1 | backend | `npm install` → `npm run dev` |
| 2 | mcp | `.\setup.ps1` → `python server.py` |
| 3 | frontend | `npm install` → `npm run dev:api` (목 데이터만: `npm run dev`) |
