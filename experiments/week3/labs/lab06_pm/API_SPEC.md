# 실습 06 · 프로젝트 관리 시스템 · API 명세서

- 대상: backend (Node.js) · frontend (React) · mcp 서버가 함께 쓰는 REST API
- 기준: `frontend/src/api/http.js` 가 호출하는 함수 · `frontend/src/api/mockData.js` 의 데이터 모양
- 표시: ✅ 프론트엔드에서 사용 중 · ➕ 추가 권장 (프론트엔드 미사용 · MCP 서버나 이후 기능용)

---

## 1. API 목록

| # | 구분 | 메서드 | 경로 | 설명 | 권한 | 상태 |
|---|---|---|---|---|---|---|
| 1 | 인증 | POST | `/auth/login` | 로그인 · 토큰 발급 | 누구나 | ✅ |
| 2 | 인증 | GET | `/auth/me` | 내 정보 | 로그인 | ✅ |
| 3 | 인증 | POST | `/auth/logout` | 로그아웃 (토큰 폐기) | 로그인 | ➕ |
| 4 | 프로젝트 | GET | `/projects` | 프로젝트 목록 (진행률 포함) | 로그인 | ✅ |
| 5 | 프로젝트 | POST | `/projects` | 새 프로젝트 | 관리자 · 매니저 | ✅ |
| 6 | 프로젝트 | GET | `/projects/:id` | 프로젝트 1개 | 접근 권한자 | ➕ |
| 7 | 프로젝트 | PATCH | `/projects/:id` | 프로젝트 수정 | 관리자 · 매니저 | ✅ |
| 8 | 프로젝트 | DELETE | `/projects/:id` | 프로젝트 삭제 | 관리자 | ➕ |
| 9 | Task | GET | `/tasks` | 전체 Task (대시보드) | 로그인 | ✅ |
| 10 | Task | GET | `/projects/:id/tasks` | 프로젝트별 Task (간트 · 칸반) | 접근 권한자 | ✅ |
| 11 | Task | POST | `/tasks` | Task 등록 | 멤버 이상 | ✅ |
| 12 | Task | PATCH | `/tasks/:id` | Task 수정 · 상태 변경 | 멤버 이상 | ✅ |
| 13 | Task | DELETE | `/tasks/:id` | Task 삭제 | 매니저 이상 | ➕ |
| 14 | Task | GET | `/tasks/new` | Agent가 등록한 새 Task (`isNew`) | 로그인 | ➕ |
| 15 | 문서 | GET | `/projects/:id/docs` | 문서 트리 + 내용 | 접근 권한자 | ✅ |
| 16 | 문서 | PUT | `/projects/:id/docs` | 문서 저장 (없으면 생성) | 멤버 이상 | ✅ |
| 17 | 문서 | GET | `/docs/search` | 문서 검색 | 로그인 | ➕ |
| 18 | 사용자 | GET | `/users` | 사용자 목록 (역할 · 프로젝트 접근) | 로그인 | ✅ |
| 19 | 사용자 | PATCH | `/users/:id` | 역할 · 프로젝트 접근 변경 | 관리자 | ✅ |
| 20 | 사용자 | POST | `/users/invite` | 사용자 초대 | 관리자 | ✅ |
| 21 | MCP | GET | `/mcp` | MCP 서버 주소 · Tool 목록 · 연결된 Agent | 관리자 | ✅ |
| 22 | 설정 | GET | `/settings/llm` | LLM 설정 (API Key 마스킹) | 관리자 | ✅ |
| 23 | 설정 | PUT | `/settings/llm` | LLM 설정 저장 | 관리자 | ✅ |
| 24 | 에이전트 | POST | `/agent/chat` | 에이전트 대화 · Task 등록 제안 | 로그인 | ✅ |
| 25 | 에이전트 | POST | `/agent/approve` | 제안 승인 → Task 등록 | 멤버 이상 | ✅ |

- 총 25개 · ✅ 19개 · ➕ 6개
- 라우터 등록 순서: `/tasks/new` 를 `/tasks/:id` 보다 먼저

---

## 2. 공통 규칙

### 주소

- 기본 주소: `http://localhost:4000/api` (프론트엔드 `.env` 의 `VITE_API_BASE_URL`)
- 요청 · 응답 본문: JSON (`Content-Type: application/json`)
- 문자 인코딩: UTF-8
- 날짜: `YYYY-MM-DD` · 시각: 밀리초 숫자(`createdAt`)

### 인증

- 로그인 응답의 `token` 을 이후 모든 요청 헤더에 넣는다
  ```http
  Authorization: Bearer <token>
  ```
- 토큰 방식: JWT 권장 · 만료 12시간
- 토큰이 없거나 만료 → `401`

### 오류 응답

- 형식 (프론트엔드는 `message` 를 그대로 화면에 표시)
  ```json
  { "message": "아이디 또는 비밀번호가 맞지 않습니다", "code": "INVALID_CREDENTIALS" }
  ```

| 상태 코드 | 뜻 | 예 |
|---|---|---|
| 200 | 성공 | 조회 · 수정 |
| 201 | 생성됨 | 프로젝트 · Task 생성 |
| 204 | 성공 · 본문 없음 | 삭제 · 로그아웃 |
| 400 | 입력값 오류 | 필수 값 누락 |
| 401 | 인증 필요 | 토큰 없음 · 만료 |
| 403 | 권한 없음 | 뷰어가 Task 등록 |
| 404 | 없음 | 존재하지 않는 Task |
| 409 | 충돌 | 같은 아이디 · 같은 문서 이름 |
| 500 | 서버 오류 | |

### 역할 · 권한

| 역할 | 값 | 할 수 있는 것 |
|---|---|---|
| 관리자 | `admin` | 전체 · 권한 관리 · MCP · LLM 설정 |
| 매니저 | `manager` | 프로젝트 생성 · 수정 · Task 삭제 |
| 멤버 | `member` | Task 등록 · 수정 · 문서 편집 |
| 뷰어 | `viewer` | 조회만 |

- 프로젝트 데이터는 그 프로젝트에 접근 권한이 있는 사용자만 (`user.projects` 에 포함) · 관리자는 전체

---

## 3. 데이터 모델

### User

| 필드 | 타입 | 설명 |
|---|---|---|
| `id` | string | |
| `loginId` | string | 로그인 아이디 |
| `name` | string | 이름 |
| `email` | string | |
| `role` | `admin` · `manager` · `member` · `viewer` | 역할 |
| `projects` | string[] | 접근 가능한 프로젝트 id |

- 비밀번호는 응답에 절대 넣지 않는다 · DB에는 bcrypt 해시(`password_hash`)만 저장

### Project

| 필드 | 타입 | 설명 |
|---|---|---|
| `id` | string | |
| `name` | string | 이름 |
| `description` | string | 설명 |
| `color` | string | 대표 색 (`#2F6FEB`) |
| `status` | `대기` · `진행` · `검토` · `완료` | 상태 |
| `startDate` | `YYYY-MM-DD` | 시작일 · 간트차트 기준일 |
| `members` | string[] | 참여자 user id |
| `progress` | number (0~1) | **계산 값** · Task 진행률 평균 (완료 = 1) |
| `taskCount` | number | **계산 값** · Task 수 |

### Task

| 필드 | 타입 | 설명 |
|---|---|---|
| `id` | string | |
| `projectId` | string | |
| `title` | string | 이름 |
| `description` | string | 설명 |
| `status` | `todo` · `doing` · `review` · `done` | 대기 · 진행 · 검토 · 완료 |
| `assignee` | string \| null | 담당자 user id |
| `start` | number | 프로젝트 시작일부터 며칠째 시작 (간트차트) |
| `duration` | number | 기간(일) |
| `progress` | number (0~1) | 진행률 · `done` 이면 1 |
| `createdBy` | `user` · `agent` | 등록 주체 |
| `isNew` | boolean | Agent가 등록하고 아직 아무도 옮기지 않음 → 칸반 `NEW · Agent` 표시 |
| `createdAt` | number | 등록 시각 (밀리초) |

### DocGroup · Doc

| 필드 | 타입 | 설명 |
|---|---|---|
| `folder` | string | 폴더 이름 (`기획` · `설계`) |
| `files` | Doc[] | 문서 목록 |
| `files[].name` | string | 파일 이름 (`API.md`) |
| `files[].content` | string | 마크다운 내용 |

### LlmSettings

| 필드 | 타입 | 설명 |
|---|---|---|
| `provider` | `openrouter` · `openai` · `anthropic` · `ollama` | |
| `model` | string | 모델 이름 |
| `baseUrl` | string | API 주소 |
| `apiKey` | string | 응답에서는 마스킹 (`••••••••abcd`) · DB에는 암호화해서 저장 |
| `temperature` | number (0~1) | |
| `useInAgent` | boolean | Agent에서 사용 |
| `allowTools` | boolean | Tool 호출 허용 |
| `saveHistory` | boolean | 대화 기록 저장 |

---

## 4. 상세 명세

### 4-1. 인증

#### POST `/auth/login` · 로그인 ✅

- 요청
  ```json
  { "loginId": "admin", "password": "admin1234" }
  ```
- 응답 `200`
  ```json
  {
    "token": "eyJhbGciOi...",
    "user": { "id": "u1", "loginId": "admin", "name": "김관리", "email": "admin@example.com", "role": "admin", "projects": ["p1", "p2", "p3"] }
  }
  ```
- 오류: `400` 값 누락 · `401` 아이디 / 비밀번호 불일치
- 서버 처리: `password` 를 bcrypt로 `password_hash` 와 비교

#### GET `/auth/me` · 내 정보 ✅

- 응답 `200`: User
- 오류: `401`
- 프론트엔드는 새로고침 시 이 API로 로그인 상태를 복구

#### POST `/auth/logout` · 로그아웃 ➕

- 응답 `204`
- 토큰 차단 목록에 추가 (JWT 사용 시)

### 4-2. 프로젝트

#### GET `/projects` · 프로젝트 목록 ✅

- 응답 `200`: Project[] (`progress` · `taskCount` 포함)
  ```json
  [
    { "id": "p1", "name": "프로젝트 A", "description": "사내 업무 포털 리뉴얼", "color": "#2F6FEB",
      "status": "진행", "startDate": "2026-12-01", "members": ["u1", "u2", "u3"], "progress": 0.37, "taskCount": 9 }
  ]
  ```
- 내가 접근할 수 있는 프로젝트만 (관리자는 전체)

#### POST `/projects` · 새 프로젝트 ✅

- 요청
  ```json
  { "name": "프로젝트 E", "description": "설명", "color": "#7C5CFF", "startDate": "2026-12-08" }
  ```
- 필수: `name`
- 응답 `201`: Project (`status` = `대기`, `progress` = 0)
- 서버 처리: 만든 사람을 `members` 에 추가 · 빈 문서 폴더(`기획` · `설계`) 생성

#### GET `/projects/:id` · 프로젝트 1개 ➕

- 응답 `200`: Project · 오류 `403` · `404`

#### PATCH `/projects/:id` · 프로젝트 수정 ✅

- 요청: 바꿀 필드만
  ```json
  { "status": "검토", "members": ["u1", "u3"] }
  ```
- 응답 `200`: Project

#### DELETE `/projects/:id` · 프로젝트 삭제 ➕

- 응답 `204` · 소속 Task · 문서도 함께 삭제

### 4-3. Task

#### GET `/tasks` · 전체 Task ✅

- 쿼리 (선택)

| 이름 | 예 | 설명 |
|---|---|---|
| `status` | `todo` | 상태로 거르기 |
| `sort` | `recent` | 최근 등록 순 |
| `limit` | `5` | 개수 |

- 응답 `200`: Task[] (내가 접근할 수 있는 프로젝트의 Task만)

#### GET `/projects/:id/tasks` · 프로젝트별 Task ✅

- 응답 `200`: Task[]
  ```json
  [
    { "id": "t4", "projectId": "p1", "title": "백엔드 API", "description": "Node.js · 인증 · Task CRUD",
      "status": "doing", "assignee": "u3", "start": 6, "duration": 5, "progress": 0.3,
      "createdBy": "user", "isNew": false, "createdAt": 1796496922750 }
  ]
  ```

#### POST `/tasks` · Task 등록 ✅

- 요청
  ```json
  { "projectId": "p1", "title": "Docker 구성", "status": "todo", "assignee": "u1", "start": 11, "duration": 2 }
  ```
- 필수: `projectId` · `title`
- 기본값: `status` = `todo` · `progress` = 0 · `start` = 0 · `duration` = 3 · `createdBy` = `user` · `isNew` = false
- 응답 `201`: Task

#### PATCH `/tasks/:id` · Task 수정 · 상태 변경 ✅

- 요청: 바꿀 필드만 (칸반에서 끌어 옮기면 아래처럼 호출)
  ```json
  { "status": "doing", "isNew": false }
  ```
- 서버 처리: `status` = `done` 이면 `progress` = 1
- 응답 `200`: Task · 오류 `404`

#### DELETE `/tasks/:id` · Task 삭제 ➕

- 응답 `204`

#### GET `/tasks/new` · 새 Task ➕

- Agent가 등록하고 아직 확인 안 된 Task (`isNew` = true)
- 응답 `200`: Task[]
- MCP tool `get_new_tasks` 가 사용

### 4-4. 문서

#### GET `/projects/:id/docs` · 문서 트리 ✅

- 응답 `200`: DocGroup[]
  ```json
  [
    { "folder": "기획", "files": [{ "name": "요구사항.md", "content": "# 요구사항\n..." }] },
    { "folder": "설계", "files": [{ "name": "API.md", "content": "# API 설계\n..." }] }
  ]
  ```
- 문서가 많아지면 목록에서 `content` 를 빼고 문서 1개 조회 API로 나누는 것을 검토

#### PUT `/projects/:id/docs` · 문서 저장 ✅

- 요청
  ```json
  { "folder": "설계", "name": "API.md", "content": "# API 설계\n..." }
  ```
- 같은 폴더 · 이름이 있으면 덮어쓰기, 없으면 생성
- 응답 `200`: `{ "folder", "name", "content" }`

#### GET `/docs/search?q=로그인&projectId=p1` · 문서 검색 ➕

- 응답 `200`
  ```json
  [{ "projectId": "p1", "folder": "설계", "name": "API.md", "snippet": "... POST /api/auth/login 로그인 ..." }]
  ```
- MCP tool `search_docs` 가 사용

### 4-5. 사용자 · 권한

#### GET `/users` · 사용자 목록 ✅

- 응답 `200`: User[]

#### PATCH `/users/:id` · 역할 · 프로젝트 접근 변경 ✅

- 요청
  ```json
  { "role": "manager", "projects": ["p1", "p2"] }
  ```
- 응답 `200`: User
- 오류: `403` 관리자가 아님 · 자기 자신의 역할은 바꿀 수 없음

#### POST `/users/invite` · 사용자 초대 ✅

- 요청
  ```json
  { "name": "홍길동", "email": "hong@example.com", "role": "member" }
  ```
- 응답 `201`: User (`projects` = []) + `tempPassword` (임시 비밀번호 · 이 응답에서 한 번만 제공)
- 서버 처리: 아이디 = 이메일 앞부분 (겹치면 숫자 붙임) · 오류 `409` 같은 이메일

### 4-6. MCP

#### GET `/mcp` · MCP 연결 정보 ✅

- 응답 `200`
  ```json
  {
    "url": "http://localhost:8000/mcp",
    "running": true,
    "tools": [
      { "name": "search_docs", "description": "기획/설계 문서 검색" },
      { "name": "index_docs", "description": "문서를 Qdrant 에 저장" },
      { "name": "read_doc", "description": "문서 전체 읽기" },
      { "name": "create_doc", "description": "문서 새로 만들기" },
      { "name": "update_doc", "description": "문서 수정" },
      { "name": "list_projects", "description": "프로젝트 목록" },
      { "name": "create_project", "description": "프로젝트 만들기" },
      { "name": "list_tasks", "description": "프로젝트 Task 목록" },
      { "name": "get_new_tasks", "description": "새로 올라온 Task 읽기" },
      { "name": "create_task", "description": "Task 등록" },
      { "name": "update_task", "description": "Task 상태 변경" }
    ],
    "agents": [
      { "name": "Claude Desktop", "color": "#F59F00", "connected": true },
      { "name": "ChatGPT", "color": "#12B886", "connected": true },
      { "name": "시스템 내 Agent", "color": "#7C5CFF", "connected": true }
    ]
  }
  ```
- `running`: backend가 `MCP_URL` 로 요청해 응답이 오면 true (1.5초 안에 응답 없으면 false)
- `tools`: mcp 서버가 제공하기로 한 tool 목록 (5장)

### 4-7. LLM 설정

#### GET `/settings/llm` · LLM 설정 ✅

- 응답 `200`: LlmSettings (`apiKey` 는 마스킹 · 키가 없으면 `""`)
  ```json
  { "provider": "openrouter", "model": "openai/gpt-5.4-nano", "baseUrl": "https://openrouter.ai/api/v1",
    "apiKey": "••••••••abcd", "temperature": 0.3, "useInAgent": true, "allowTools": true, "saveHistory": false }
  ```

#### PUT `/settings/llm` · LLM 설정 저장 ✅

- 요청: LlmSettings 전체
- `apiKey` 가 비어 있거나 `••••` 로 시작하면 기존 키 유지
- 저장 위치: `llm_settings` 테이블 (`api_key` 는 암호화)
- 응답 `200`: `{ "ok": true }`

### 4-8. 에이전트

#### POST `/agent/chat` · 에이전트 대화 ✅

- 요청
  ```json
  { "message": "프로젝트 A에 '로그인 API 개발' Task 등록해줘. 마감은 금요일", "projectId": "p1" }
  ```
  - `projectId`: 화면에서 선택 중인 프로젝트 (문장에 프로젝트 이름이 없을 때 기본값)
  - `history` (선택): 이전 대화 `[{ "role": "user" | "assistant", "content": "..." }]` · 20개 이하
- 응답 `200` · 일반 답변
  ```json
  { "reply": "프로젝트 A 진행률은 37%예요.\n대기 3 · 진행 3 · 검토 1 · 완료 2", "mode": "rule" }
  ```
  - `mode`: `llm` = LLM이 답함 · `rule` = LLM 미설정이라 규칙 기반으로 답함
- 응답 `200` · Task 등록 제안 (바로 등록하지 않음 · 사람이 승인해야 등록)
  ```json
  {
    "reply": "아래 내용으로 Task를 등록할까요?",
    "proposal": { "title": "로그인 API 개발", "projectId": "p1", "projectName": "프로젝트 A", "status": "todo", "due": "금요일" }
  }
  ```
- 서버 처리
  - LLM 사용 조건: `useInAgent` = true · `model` · `baseUrl` 있음 · `apiKey` 있음 (Ollama는 키 없어도 됨)
  - 조건이 맞으면 `llm_settings` 로 LLM 호출 (OpenAI 호환 `/chat/completions` · tool 호출 최대 5회)
  - 조건이 안 맞으면 규칙 기반 응답 (Task 등록 · 진행 현황 · 새 Task · 문서 검색 문장만 이해)
  - `create_task` 를 호출하려는 경우 실행하지 않고 `proposal` 로 돌려준다
  - `saveHistory` = true 면 `chat_logs` 테이블에 대화 저장
- 오류: `400` message 누락 · `503` LLM 호출 실패

#### POST `/agent/approve` · 제안 승인 ✅

- 요청: `/agent/chat` 응답의 `proposal` 그대로
- 응답 `201`: 생성된 Task (`createdBy` = `agent`, `isNew` = true)
- 취소는 서버 호출 없음 (화면에서만 '취소됨' 표시)

---

## 5. MCP tool ↔ API 연결

- mcp 서버는 아래처럼 API를 tool로 감싼다 · 인증은 MCP 전용 토큰(서비스 계정) 사용
  - backend `.env` 의 `MCP_TOKEN` 값을 mcp 서버가 `Authorization: Bearer <MCP_TOKEN>` 으로 보냄
  - 이 토큰으로 `POST /tasks` 하면 `createdBy` = `agent` · `isNew` = true 로 저장

- 구현: `mcp/server.py` (Python · `mcp` 2.x MCPServer · Streamable HTTP `http://localhost:8000/mcp`)

| MCP tool | 호출 API | 입력 |
|---|---|---|
| `list_projects` | GET `/projects` | - |
| `create_project` | POST `/projects` | `name`, `description?`, `start_date?` |
| `list_tasks` | GET `/projects/:id/tasks` | `project_id` |
| `get_new_tasks` | GET `/tasks/new` | - |
| `search_docs` | Qdrant 하이브리드 검색 (`QDRANT_URL` 없으면 GET `/docs/search`) | `query`, `project_id?` |
| `index_docs` | GET `/projects/:id/docs` → Qdrant 저장 | `project_id?` |
| `read_doc` | GET `/projects/:id/docs` 에서 문서 1개 | `project_id`, `folder`, `name` |
| `create_doc` | PUT `/projects/:id/docs` (없을 때만 · 있으면 오류) → Qdrant 설정 시 `index_docs` | `project_id`, `folder`, `name`, `content` |
| `update_doc` | PUT `/projects/:id/docs` (있을 때만 · 전체 덮어쓰기) → Qdrant 설정 시 `index_docs` | `project_id`, `folder`, `name`, `content` |
| `create_task` | POST `/tasks` (`createdBy` = `agent`, `isNew` = true) | `project_id`, `title`, `description?`, `duration_days?` |
| `update_task` | PATCH `/tasks/:id` | `task_id`, `status?`, `progress?` |

- 처음 5개(`search_docs` · `list_projects` · `get_new_tasks` · `create_task` · `update_task`) + 외부 Agent가 Task id · 문서 전문을 얻기 위한 `list_tasks` · `read_doc` + Qdrant 저장용 `index_docs` + 프로젝트 · 문서 생성 / 수정용 `create_project` · `create_doc` · `update_doc` (총 11개)
- MCP 토큰으로 만든 프로젝트는 참여자 · 접근 권한이 비어 있음 → 관리자만 보임 (권한 관리 화면에서 접근 권한 부여)
- 외부 Agent의 `create_task` 는 승인 없이 바로 등록 (서비스 내 에이전트만 승인 카드 사용)

---

## 6. DB 테이블 (참고)

| 테이블 | 주요 컬럼 |
|---|---|
| `users` | id, login_id, password_hash, name, email, role |
| `projects` | id, name, description, color, status, start_date |
| `project_members` | project_id, user_id |
| `user_project_access` | user_id, project_id |
| `tasks` | id, project_id, title, description, status, assignee, start, duration, progress, created_by, is_new, created_at |
| `docs` | id, project_id, folder, name, content, updated_at |
| `llm_settings` | provider, model, base_url, api_key(암호화), temperature, use_in_agent, allow_tools, save_history |
| `mcp_agents` | name, color, connected |
| `chat_logs` | user_id, role, content, created_at |

- 구현: `backend/src/db.js` (SQLite · Node.js 내장 `node:sqlite`)
