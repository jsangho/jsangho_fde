# 실습 06 · 프로젝트 관리 시스템 · backend

Node.js · Express · SQLite 로 만든 REST API. 명세는 [../API_SPEC.md](../API_SPEC.md)

- Node.js 22.13 이상 (내장 `node:sqlite` 사용 → DB 드라이버 설치 · 빌드 없음)
- 처음 실행하면 `data/pm.db` 를 만들고 초기 데이터를 넣음 (frontend 목 데이터와 같은 내용)

## 실행

```bash
npm install
cp .env.example .env
npm run dev
```

- 주소: http://localhost:4000/api
- `.env` 의 `JWT_SECRET` · `APP_SECRET` · `MCP_TOKEN` 은 긴 임의 문자열로 바꾸기
  ```bash
  node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"
  ```
- 계정 (초기 데이터)

| 아이디 | 비밀번호 | 역할 |
|---|---|---|
| admin | admin1234 | 관리자 |
| manager | manager1234 | 매니저 |
| dev1 · dev2 | dev1234 | 멤버 |
| viewer | viewer1234 | 뷰어 |

## 프론트엔드와 함께 실행

```bash
cd ../frontend
npm run dev:api
```

- `dev:api` = `.env.api` 사용 (`VITE_USE_MOCK=false` · `VITE_API_BASE_URL=http://localhost:4000/api`)
- 프론트엔드 주소가 5173 이 아니면 backend `.env` 의 `CORS_ORIGIN` 에 추가

## 명령

| 명령 | 하는 일 |
|---|---|
| `npm run dev` | 서버 실행 · 파일 바꾸면 자동 재시작 |
| `npm start` | 서버 실행 |
| `npm run smoke` | API 점검 (서버 실행 중에 · 25개 API · 82개 확인) |
| `npm run reset` | DB 초기화 (서버를 끄고 실행) |

- `smoke` 는 데이터를 바꾸므로 끝나면 `reset` 권장

## 폴더

```
src/
  server.js        ← Express 앱 · 라우터 연결 · 오류 응답 { message, code }
  config.js        ← 환경 변수
  db.js            ← 테이블 생성 · 초기 데이터
  seedData.js      ← 초기 데이터 (frontend/src/api/mockData.js 복사)
  auth.js          ← JWT 인증 · 역할 권한 · 프로젝트 접근 확인 · MCP 서비스 토큰
  crypto.js        ← API Key 암호화 (AES-256-GCM)
  services.js      ← 프로젝트 · Task · 문서 조회 / 변경 (라우터 · 에이전트 공용)
  routes/
    auth.js        ← /auth
    projects.js    ← /projects · 프로젝트별 Task · 문서
    tasks.js       ← /tasks
    users.js       ← /users · /docs/search
    settings.js    ← /mcp · /settings/llm
    agent.js       ← /agent/chat · /agent/approve
  agent/
    tools.js       ← 에이전트 tool (MCP tool 과 같은 이름)
    llm.js         ← LLM 호출 (OpenAI 호환 /chat/completions + tool 호출)
    rules.js       ← LLM 미설정 시 규칙 기반 응답
test/smoke.js      ← API 점검
```

## 보안 처리

- 비밀번호: bcrypt 해시만 저장 · 응답에 넣지 않음
- LLM API Key: AES-256-GCM 암호화 저장 · 응답은 마스킹 (`••••••••abcd`)
- 로그인 토큰: JWT (기본 12시간) · 로그아웃 시 토큰 차단 (서버 메모리 · 재시작하면 초기화)
- 권한: 역할(관리자 · 매니저 · 멤버 · 뷰어) + 프로젝트별 접근 (`user_project_access`)
- 에이전트의 Task 등록은 제안만 → 사람이 승인해야 등록

## 에이전트

- LLM 설정 화면에서 Provider · 모델 · API Key 를 저장하면 LLM으로 동작 (`mode: "llm"`)
  - OpenRouter · OpenAI · Anthropic(OpenAI 호환 엔드포인트) · Ollama 모두 `/chat/completions` 형식으로 호출
- 설정 전에는 규칙 기반으로 동작 (`mode: "rule"`)
  - `프로젝트 A에 '로그인 API 개발' Task 등록해줘. 마감은 금요일`
  - `프로젝트 A 진행 현황 알려줘`
  - `새로 올라온 Task 보여줘`

## MCP 서버

- [../mcp](../mcp/README.md) · Python `mcp` 2.x (MCPServer) · 이 API를 tool 11개로 감쌈
- mcp 서버는 `.env` 의 `MCP_TOKEN` 으로 이 API를 호출

## Docker

```bash
docker build -t pm-backend .
docker run -p 4000:4000 --env-file .env -v pm-data:/app/data pm-backend
```

## 아직 안 한 것

- `GET /mcp` 의 `running` 은 `MCP_URL` 에 HTTP 응답이 오는지만 확인 · 연결된 Agent 목록은 고정 값
- 실제 LLM(OpenRouter 등) 호출은 테스트용 가짜 LLM 서버로만 확인
