# 실습 06 · 개발 프로젝트 관리 시스템 · frontend

React(Vite) 프론트엔드. 디자인 시안은 `svg-components/` (`png/pm-*.png`, `pm_design.py`)

- 이번 범위는 **프론트엔드만**
- 백엔드(Node.js API) · MCP 서버 · DB는 별도. 지금은 **목 데이터**로 동작

## 실행

```bash
npm install
npm run dev
```

- 주소: http://localhost:5173
- 목 데이터 계정: `admin / admin1234` (그 외 `manager`, `dev1`, `viewer` · `src/api/mockData.js`)
- 목 데이터는 브라우저 localStorage에 저장 → 처음 상태로 되돌리려면 개발자 도구에서 `localStorage.removeItem('pm-mock-db-v1')`

## 화면 (1화면 = 1페이지)

| 경로 | 화면 | 우측 에이전트 |
|---|---|---|
| `/login` | 로그인 | - |
| `/dashboard` | 대시보드 · 전체 진행사항 | 패널 |
| `/projects` | 프로젝트 관리 · 새 프로젝트 | 패널 |
| `/gantt` | 간트차트 | 패널 |
| `/kanban` | 칸반보드 · 끌어서 상태 변경 · `NEW · Agent` 표시 | 패널 |
| `/docs` | 문서 · md 트리 + 뷰어(react-markdown) · 편집 | 패널 |
| `/agent` | 에이전트 · 전체 화면 채팅 · Task 승인 / 취소 | - |
| `/admin/permissions` | 권한 관리 · 역할 · 프로젝트 접근 | 접힌 사이드 |
| `/admin/mcp` | MCP 연결 · 서버 주소 · Tool 목록 · 연결 설정 예시 | 접힌 사이드 |
| `/admin/llm` | LLM 설정 · Provider · 모델 · API Key · Temperature | 접힌 사이드 |

- 좌측 메뉴 맨 위 프로젝트 선택 → 간트차트 · 칸반보드 · 문서가 선택한 프로젝트 기준으로 바뀜
- 에이전트 대화는 패널과 에이전트 페이지가 공유
- 목 에이전트가 알아듣는 말 (실제로는 backend agent가 LLM + MCP tool로 처리)
  - `프로젝트 A에 '로그인 API 개발' Task 등록해줘. 마감은 금요일` → 승인 카드 → 승인하면 칸반 대기 열에 `NEW · Agent`
  - `프로젝트 A 진행 현황 알려줘`
  - `새로 올라온 Task 보여줘`

## 폴더

```
src/
  api/
    index.js      ← 화면은 여기 api 만 사용 (목 / 실제 API 전환)
    mock.js       ← 목 API
    mockData.js   ← 목 데이터 (프로젝트 · Task · 문서 · 사용자 · MCP · LLM)
    http.js       ← 실제 백엔드 호출 (fetch)
  components/     ← 기본 컴포넌트 (ui.jsx · AgentChat.jsx · icons.jsx)
  layout/         ← 헤더 · 좌측 메뉴 · 에이전트 패널
  pages/          ← 화면 10개
  AppContext.jsx  ← 로그인 · 현재 프로젝트 · 에이전트 대화 상태
  styles.css      ← 디자인 토큰 (svg-components 의 T 와 동일)
```

## 백엔드 연결

- backend 실행 방법: [../backend/README.md](../backend/README.md)
- 프론트엔드를 실제 backend 에 붙여 실행

```bash
npm run dev:api
```

- `dev:api` 는 `.env.api` 를 사용

```
VITE_USE_MOCK=false
VITE_API_BASE_URL=http://localhost:4000/api
```

전체 API 명세 · 요청 / 응답 예시 · 권한 · MCP tool 연결: [../API_SPEC.md](../API_SPEC.md)

`src/api/http.js` 가 호출하는 API 요약

| 메서드 | 경로 | 응답 |
|---|---|---|
| POST | `/auth/login` | `{ token, user }` |
| GET | `/auth/me` | user |
| GET · POST | `/projects` | 프로젝트 목록 (`progress`, `taskCount` 포함) · 생성 |
| PATCH | `/projects/:id` | 프로젝트 |
| GET | `/tasks` · `/projects/:id/tasks` | Task 목록 |
| POST · PATCH | `/tasks` · `/tasks/:id` | Task |
| GET · PUT | `/projects/:id/docs` | `[{ folder, files: [{ name, content }] }]` |
| GET · PATCH | `/users` · `/users/:id` | 사용자 (`role`, `projects`) |
| POST | `/users/invite` | 사용자 |
| GET | `/mcp` | `{ url, running, tools, agents }` |
| GET · PUT | `/settings/llm` | LLM 설정 (API Key는 마스킹해서 응답) |
| POST | `/agent/chat` | `{ reply, proposal? }` |
| POST | `/agent/approve` | 생성된 Task |

- 인증: `Authorization: Bearer <token>` (sessionStorage `pm-token`)
- Task 필드: `id, projectId, title, description, status(todo·doing·review·done), assignee, start, duration, progress, createdBy(user·agent), isNew`
- 비밀번호 · API Key 암호화 저장은 백엔드 책임
