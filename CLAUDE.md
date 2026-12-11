# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 개발 규칙

- 개발 중 Claude API를 호출하는 코드는 기본적으로 `claude-haiku-5-5` 모델만 사용한다. 여기에는 테스트 파일, 평가 스크립트, 일회성 실험 스크립트가 모두 포함된다.
- 예외: 사용자가 새로 발급한 API 키를 쓸 때만 다른 모델을 허용한다. 모델은 `.env`에 `CLAUDE_MODEL`을 `CLAUDE_API_KEY`와 같은 파일에 적어 지정하고, 키가 없으면 기본(haiku)으로 돌아간다. `experiments/week1/llm_assignment/common/llm.py`는 `CLAUDE_MODEL`을, `experiments/week1/llm_work/`는 `CLAUDE_MODEL_WORK`를 읽는다. `experiments/week1/llm_work/`의 기본 모델은 `.env`의 `CLAUDE_MODEL_WORK`(현재 haiku)다. 정확도가 낮은 작업만 환경변수로 `CLAUDE_MODEL_WORK=claude-sonnet-5-5`를 지정해 소넷으로 돌리고, `.env`는 바꾸지 않는다(사용자 지시: 기본은 haiku, 정확도가 낮을 때만 소넷). `experiments/week1/llm/`, `backend/`의 하드코딩된 haiku는 그대로다.
- 예외 (2026-12-03, 사용자 지시): `experiments/week2/RAG_work/`의 RAG 실험은 새 키 조건 없이 환경변수 `CLAUDE_MODEL_RAG`로 모델을 지정할 수 있다. 기본은 haiku이고 `.env`는 바꾸지 않는다. 모델을 바꿔 돌린 실험은 `RUN_LOG.md`에 모델 이름과 함께 기록한다. 다른 폴더는 위의 새 키 규칙을 그대로 따른다.
- API 키는 `.env`의 `CLAUDE_API_KEY`에서 읽는다. 키 값을 코드나 로그에 쓰지 않는다.
- Python 실행은 프로젝트의 `venv`에서 한다.

## Commands

The project has no git repo, test runner, linter, or build step. Use the project venv: `venv/bin/python`.

- Build the screens (from `frontend/`): `npm run build` (writes `frontend/out/`). Run the web service (from `backend/`): `uvicorn core.app:app --reload`. `core/app.py` loads `.env` from the project root.
- Run an evaluation (real API calls, so keep `--limit` small for smoke tests):
  - `venv/bin/python backend/eval/eval_classify.py --classifier v4 --limit 5 --name smoke`
  - `venv/bin/python backend/eval/eval_extract_metrics.py --extractor v3 --no-judge --limit 5 --name smoke`
  - `venv/bin/python backend/eval/eval_extract.py --extractor v2 --limit 5`
  - `venv/bin/python backend/eval/eval_score.py --scorer v3 --limit 5 --name smoke`
- Single test case: no flag exists. `--limit N` runs the first N cases of the `*.jsonl` file. Scripts resolve paths from `__file__`, so they can run from any directory.
- Web service tests (no LLM calls, no pytest installed): run each file directly, e.g. `venv/bin/python backend/tests/test_proposals_app.py`. There are 34 files under `backend/tests/`; each prints `모두 통과` and exits 0 when it passes. Run all of them after any change under `backend/`.
- Eval flags: `--name` labels the run, `--changes` records what differs from the previous run, `--workers` sets concurrency (default 5). Outputs go under `backend/eval/` (`results/`, `runs*/`).

## Architecture

- **Folders.** `backend/` is the Python server (FastAPI). `frontend/` is the Next.js (App Router, static export) screen project: sources in `frontend/app/`, `frontend/components/`, `frontend/lib/`; `npm run build` writes `frontend/out/`, which `backend/routers/pages.py` serves (`/x` → `out/x/index.html`, `/my/...` → the customer screen). `frontend/legacy-html/` keeps the old HTML screens for reference only. `experiments/` holds the research folders `week1/llm/` (prompt experiments), `week1/llm_work/` (extraction, scoring, evaluation sets and reports), and `week1/llm_assignment/` (the Few-NERD assignment). `.env` and `venv/` stay at the project root.
- **Run.** Build screens from `frontend/` (`npm run build`), then from `backend/`: `uvicorn core.app:app --reload`. `core/app.py` loads `.env` from the project root.
- **Evals.** `backend/eval/` holds one script per task, the gold data as `*.jsonl`, and the run outputs. The scripts put the `experiments/week1/llm/` modules and `backend/` on `sys.path`.
- **Production prompts.** The server's event prompts are `backend/apps/event_desk/adapters/outbound/repositories/llm/event_prompts.py`, with the tool definitions and output schemas in `.../llm/event_config.py`. `.../llm/prompts.py` is no longer used by the server; only `backend/eval/eval_classify.py` imports it as the "current" baseline. IT 문의 기능은 2026-11-27에 삭제되었다.
- **Event request pipeline.** `POST /api/chat` (domain `event`) calls `apps/event_desk/app/use_cases/interactor/event_analysis.py`: classify, extract, venue and equipment lookups, the tool-use loop, condition checks, scoring, and the request log. Any other `domain` gets 400.
- **Session state.** Login sessions are in an in-memory registry keyed by token, saved (tokens and user IDs only) to `backend/data/sessions.json`. Expiry is 8 hours idle. The conversation state per session (`apps/event_desk/domain/entities/chat_state.py`) is the event history (`WINDOW_TURNS` = 4 turns), the event fact log, usage totals, and the last analysis.
- **Prompt caching.** The fixed prefix of each model call (tools + system prompt) carries `cache_control` (`apps/event_desk/adapters/outbound/repositories/llm/gateway.py`). Per-request values go only in the last user message.

### Backend code layout (`backend/`)

One app, `apps/event_desk/`, plus app-wide wiring in `core/`. The backend's own rules are in `backend/CLAUDE.md`. Dependencies point inward only.

- `core/app.py` — FastAPI wiring: middleware, exception handlers, route registration, the `run_event_request` wrapper. Tests use `import core.app as A`.
- `core/adapters/inbound/api/v1/pages.py` — serves the exported screens from `frontend/out`.
- `apps/event_desk/domain/entities/` — pure rules and state records (statuses, limits, quotes, validation, event checks, the chat session record). No imports of FastAPI, SQLite, the LLM client, or `core`.
- `apps/event_desk/app/use_cases/interactor/` — use cases (services). They depend on `domain/` and `app/ports/outbound/repository.py` only.
- `apps/event_desk/app/ports/outbound/repository.py` — `typing.Protocol` interfaces (proposal book, ledger, resources, tasks, sessions, LLM gateway, request log, drafter, ...).
- `apps/event_desk/adapters/inbound/api/v1/` — FastAPI routers. They parse input, call a service, and return its result. `api/schemas/` holds the pydantic request models. Service errors are registered in `core/app.py` and returned as `{"detail": ...}`.
- `apps/event_desk/adapters/outbound/repositories/` — concrete implementations: `proposals_db.py` (SQLite), `customer_auth.py` (password hashing, lockout), `stores.py`, `llm/` (gateway, event prompts, config), `callsheet.py`, and the rest.
- `apps/event_desk/dependencies/providers.py` — builders that connect adapters to ports (the composition point; only this file knows the concrete implementations).
- Empty placeholders for kinds of code not yet written: `adapters/inbound/{grpc,websocket}`, `adapters/outbound/{mappers,orm,pg}`, `app/dto`, `domain/value_objects`, `alembic/`.
- `tests/` — all test scripts (34 files). `scripts/` — operator tools (`set_staff_password.py`). `eval/` — evaluation scripts. `docs/` — backend documents.

Rules for new code: put rules in `domain/` or in use cases, not in routers or `core/app.py`. When a test or script replaces a module global (for example `A.EVENTS`, `A.save_users`, `A.SESSIONS_FILE`, `A.LOG_PATH`), the adapter must look it up at call time, not capture it at import.

### Test isolation (required)

Running `backend/tests/` must never write to the real data: `backend/data/users_db.json`, `events_db.json`, `proposals.db`, `sessions.json`, `settings.json`, `data/backup/`, and `backend/logs/requests.jsonl`. Tests must also never call the real model: replace `A.run_event_request` with a fake, or give a fake `A.client`. Before any login, save, write, or model call, redirect the path or stub the writer: `A.SESSIONS_FILE`, `A.save_users`, `A._save_events`, `A.BACKUP_DIR`, `A.SETTINGS_FILE`, `A.LOG_PATH`, and `P.DB_PATH` (then `P.init_db()`). Check that `backend/data/sessions.json` is `{}` after a run.

## Work State Management

Claude manages the three files below on its own. The user does not need to ask for these updates.

- `docs/SPEC.md`: the goal and the done criteria. Imported below, so it loads automatically every session. Update it whenever the goal or the done criteria change.
- `docs/STATE.md`: the current state. Imported below, so it loads automatically every session. Keep it to 30 lines or fewer.
- `docs/HISTORY.md`: the work log, newest entry at the top. It is NOT imported. Do not add an `@` import for it, so it stays out of the context window.

@docs/SPEC.md
@docs/STATE.md

### Rules

1. **Session start:** read the "다음 할 일" (next steps) section of `docs/STATE.md` and continue from there.
2. **End of each step:** overwrite `docs/STATE.md` with the current state, using these four sections in this order: 지금 하는 일 (current work), 다음 할 일 (next steps), 막힌 점 (blockers), 실행 방법 (how to run). Do not append to the old content. Replace it. Keep the file within 30 lines.
3. **Goal or done-criteria change:** update `docs/SPEC.md` to match.
4. **Task completed:** add an entry at the top of `docs/HISTORY.md` with these fields: 날짜 (date), 한 일 (what was done), 결정 (decisions), 다음 할 일 (next steps). Use the absolute date (YYYY-MM-DD).
5. **Consistency:** keep the three files consistent with each other. If `STATE.md` and `SPEC.md` disagree, resolve the conflict and record the resolution in `HISTORY.md`.
