# CLAUDE.md (백엔드)

FastAPI 서버 코드다. 루트 `CLAUDE.md`의 개발 규칙(Claude API는 기본 `claude-haiku-5-5`, API 키는 `.env`의 `CLAUDE_API_KEY`에서만 읽기, Python은 프로젝트 `venv`로 실행)을 그대로 따른다.

## 실행과 테스트
- 실행(이 폴더에서): `uvicorn core.app:app --reload` (화면은 먼저 `frontend/`에서 `npm run build`).
- 테스트: `for f in tests/test_*.py; do ../venv/bin/python $f; done`. 각 파일은 `모두 통과`를 찍고 종료 코드 0이어야 한다.
- 테스트는 실제 데이터(`data/`, `logs/`)를 쓰지 않고, 실제 모델을 부르지 않는다. 쓰기 경로(`A.SESSIONS_FILE`, `A.save_users`, `A._save_events`, `A.BACKUP_DIR`, `A.SETTINGS_FILE`, `A.LOG_PATH`, `P.DB_PATH`)를 임시 경로로 바꾸고, 모델은 `A.run_event_request`를 가짜로 바꿔서 막는다. 끝나면 `data/sessions.json`이 `{}`인지 확인한다.

## 구조
- `core/` — 앱 전체 연결. `app.py`(미들웨어, 예외 처리, 라우트 등록), `adapters/inbound/api/v1/pages.py`(화면 파일 서빙).
- `apps/event_desk/` — 행사 콜 데스크 앱 하나.
  - `domain/entities/` — 규칙과 상태 기록. FastAPI, SQLite, LLM 클라이언트, `core`를 import하지 않는다.
  - `app/use_cases/interactor/` — 유스케이스(서비스). `domain/`과 `app/ports/outbound/repository.py`만 쓴다.
  - `app/ports/outbound/repository.py` — `typing.Protocol` 인터페이스(저장소, 모델 호출, 기록).
  - `adapters/inbound/api/v1/` — 라우터. 입력을 읽고 서비스를 부른 뒤 결과를 돌려준다. `api/schemas/`는 요청 모델.
  - `adapters/outbound/repositories/` — 구체 구현(SQLite, JSON 저장, `llm/` 게이트웨이와 프롬프트, 엑셀 출력 등).
  - `dependencies/providers.py` — 어댑터를 포트에 연결하는 조립 지점. 구체 구현을 아는 유일한 곳.
  - 비어 있는 자리: `adapters/inbound/{grpc,websocket}`, `adapters/outbound/{mappers,orm,pg}`, `app/dto`, `domain/value_objects`, `alembic/`.
- `tests/` — 테스트 34개 파일. `scripts/` — 운영 도구. `eval/` — 평가 스크립트. `docs/` — 백엔드 문서.

## 규칙
- 규칙은 `domain/`이나 유스케이스에 둔다. 라우터와 `core/app.py`에는 두지 않는다.
- 테스트가 `A.<이름>`으로 모듈 전역을 바꾸면, 어댑터는 import 시점이 아니라 호출 시점에 그 전역을 찾는다.
- 테스트에서 라우트를 검사할 때는 `app.routes`가 아니라 `app.openapi()`를 쓴다. 라우터가 감싸져 있어 `app.routes`로는 경로가 보이지 않는다.
