# 손님 계정과 생애주기 헥사고날 이전 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (this session, inline). Steps use checkbox (`- [ ]`) syntax.

**Goal:** 손님 계정 라우트 11개를 domain, application, ports, adapters, routers, container로 옮긴다. 응답과 저장 결과는 바꾸지 않는다.

**Architecture:** 앞선 제출 경로와 같은 구조. 규칙은 `domain/accounts.py`, 유스케이스는 `application/accounts.py`, 연결은 `adapters/accounts.py`, HTTP는 `routers/accounts.py`, 조립은 `container.py`.

**Tech Stack:** Python 3, FastAPI, 기존 JSON(`users_db.json`), SQLite(`proposals_db.py`). 테스트는 파일을 직접 실행한다.

**Spec:** `docs/superpowers/specs/2026-11-27-accounts-hex-design.md`

## Global Constraints
- 응답 본문, 상태 코드, 한국어 메시지는 `app.py` 현재 문자열과 글자 하나까지 같아야 한다.
- 상수 값은 바꾸지 않는다: 알림 보관 50건, 미가입 정리 180일, 비밀번호 최소 길이는 `CA.MIN_PASSWORD`.
- `domain/`은 외부 모듈을 import하지 않는다. `application/`은 `ports`만 쓸 수 있다.
- 실제 사용자 파일은 테스트가 건드리지 않는다. 테스트는 저장 막기와 임시 DB를 쓴다.
- git이 아니므로 커밋 대신 체크포인트(테스트 전체 실행)와 되돌리기용 복사본을 쓴다.

## Review Focus
1. 승인 상태 전이: 허용되지 않은 전이(예: 승인 대기가 아닌 상태에서 재개)는 기존처럼 응답해야 한다. → `test_transition_table`
2. 반려와 정지 사유: 반려는 사유가 없으면 400, 정지는 사유가 없어도 된다. → `test_reject_needs_reason`
3. 정리 경계: 정확히 180일 전은 정리되지 않고, 하루 더 지나면 정리된다. → `test_purge_boundary`
4. 탈퇴 후 제안 기록: 제안은 남고 주최사 연결만 끊긴다. → 기존 `test_lifecycle` (변경 없음)
5. 비밀번호 변경 시 다른 기기 세션 끊기: 현재 기기 세션은 남는다. → 기존 `test_remaining`

## File Structure
- Create: `it_web/domain/accounts.py` — 전이표, 사유 규칙, 알림 문구, 정리 기준, 비밀번호 길이
- Create: `it_web/application/accounts.py` — 유스케이스 11개
- Create: `it_web/adapters/accounts.py` — 계정 장부, 제안 연결, 세션 표
- Create: `it_web/routers/accounts.py` — 라우트 11개
- Modify: `it_web/ports.py` — `AccountBook`, `ProposalLinks`, `SessionTable` 추가
- Modify: `it_web/container.py` — `build_account_service(...)`
- Modify: `it_web/app.py` — 11개 라우트 본문 제거, `_add_notice` 제거(서비스로 이동), 라우터 연결
- Create: `it_web/tests/test_accounts_domain.py`, `it_web/tests/test_accounts_app.py`

---

### Task 0: 되돌리기 복사본과 기준선
- [ ] **Step 1:** `mkdir -p it_web/data/backup/pre_hex_2 && cp it_web/app.py it_web/data/backup/pre_hex_2/app.py`
- [ ] **Step 2:** 기준선: 테스트 11개 파일을 실행해 모두 종료 코드 0인지 확인한다. 결과를 ledger에 쓴다.
- [ ] **Step 3:** ledger 시작: `.superpowers/sdd/2026-11-27-accounts-hex/progress.md`.

### Task 1: 도메인 규칙
**Files:** Create `it_web/domain/accounts.py`, Test `it_web/tests/test_accounts_domain.py`

**Interfaces (Produces):**
- `TRANSITIONS: dict[tuple[str, str], str]` — 키는 (현재 상태, 결정), 값은 새 상태. 현재 `app.py`의 동작을 그대로 옮긴다: 결정 approve→approved, reject→rejected, suspend→suspended, resume→approved. **단, 현재 코드는 현재 상태를 보지 않고 무조건 바꾼다.** 이 동작을 유지하려면 전이표가 아니라 `DECISION_STATUS: dict[str, str]`로 둔다. (Ruling: 기존 동작 유지, 상태 검사 추가는 범위 밖.)
- `DECISION_STATUS = {"approve": "approved", "reject": "rejected", "suspend": "suspended", "resume": "approved"}`
- `needs_reason(decision: str) -> bool` — `decision == "reject"`
- `keeps_reason(decision: str) -> bool` — `decision in ("reject", "suspend")` (정지와 반려는 사유를 저장하고, 승인과 재개는 지운다)
- `notice_text(decision: str, reason: str) -> str` — 현재 `app.py`의 `notice_text` 사전과 같은 문구. approve: "가입이 승인되었습니다. 이제 제안을 낼 수 있습니다.", resume: "이용 정지가 풀렸습니다. 다시 제안을 낼 수 있습니다.", reject: "가입이 반려되었습니다. 사유: " + reason, suspend: "이용이 일시 정지되었습니다." + (" 사유: " + reason if reason else "")
- `NOTICE_LIMIT = 50`
- `GUEST_IDLE_DAYS = 180`
- `is_idle_guest(last_activity: float, created_at_ts: float, now: float) -> bool` — `max(last, created) < now - GUEST_IDLE_DAYS * 86400`. 경계: 정확히 `cutoff`와 같으면 정리하지 않는다(`<` 사용).
- `password_too_short(password: str, minimum: int) -> bool`

- [ ] **Step 1: 실패하는 테스트 작성.** 위 Interfaces를 검사한다. 특히 `is_idle_guest(last=0, created=0, now=180*86400)`는 False, `now=180*86400+1`은 True.
- [ ] **Step 2:** 실행해 ImportError로 실패하는 것을 확인한다.
- [ ] **Step 3:** `domain/accounts.py`를 구현한다.
- [ ] **Step 4:** 실행해 통과를 확인한다. 체크포인트: 테스트 11개 파일 종료 코드 0.

### Task 2: 포트와 어댑터
**Interfaces (Produces, `ports.py`):**
- `AccountBook`: `get(uid) -> dict|None`, `customer_accounts() -> list[(uid, rec)]` (kind가 guest가 아닌 customer), `pending_customers() -> list[(uid, rec)]`, `guest_accounts() -> list[(uid, rec)]`, `exists(uid) -> bool`, `role(uid) -> str`, `set_field(uid, **fields) -> None`, `add_notice(uid, text, at) -> None`, `mark_notices_read(uid) -> None`, `remove(uid) -> None`, `save() -> None`
- `ProposalLinks`: `list_for_customer(cid) -> list`, `get_for_customer(cid, pid) -> dict|None`, `cancel_for_customer(cid, pid) -> str`, `customer_notices(pid) -> list`, `detach_owner(cid) -> int`, `last_activity(cid) -> float|None`
- `SessionTable`: `drop_user(uid, keep_token: str|None=None) -> None` (세션을 지우고 저장한다)

**Files:** Modify `it_web/ports.py`; Modify `it_web/adapters/stores.py`? → **새 파일** `it_web/adapters/accounts.py`.

- [ ] **Step 1:** 어댑터 단위 테스트를 추가한다(임시 dict와 가짜 저장 함수로 `JsonAccountBook.add_notice`가 50건만 남기는지, `SessionTable.drop_user`가 keep_token을 남기는지 확인). 실패를 본다.
- [ ] **Step 2:** 구현. `JsonAccountBook(users: dict, save)`는 `app.USERS`를 감싼다. `SqlProposalLinks(pdb)`는 PDB 함수를 그대로 부른다. `SessionTable(sessions: dict, save_sessions: Callable)`는 `app.SESSIONS`와 `_save_sessions`를 감싼다. `save_users`와 `_save_sessions`는 람다로 넘긴다.
- [ ] **Step 3:** 통과 확인. 체크포인트.

### Task 3: 유스케이스
**Files:** Create `it_web/application/accounts.py`, Test `it_web/tests/test_accounts_app.py`

**Interfaces (Produces):** `AccountService(book, links, sessions, clock, min_password, customer_reply?)` 와 메서드:
- `change_password(uid, old, new) -> None` — 옛 비밀번호 검사(401 "현재 비밀번호가 맞지 않습니다."), 길이 검사(400 "새 비밀번호는 {min}자 이상이어야 합니다."), 해시 저장, 현재 토큰 빼고 세션 끊기. 해시 함수는 `customer_auth.hash_password`를 주입받는다(`hasher`, `verifier` 인자).
- `reset_password(login_id, new) -> None` — 손님 계정 확인(404 "손님 계정이 아닙니다."), 길이 검사(400 "비밀번호는 {min}자 이상이어야 합니다."), 저장, 세션 모두 끊기.
- `list_proposals(cid) -> list[dict]` — 응답 항목 형식은 `app.py` `my_proposals`와 같다.
- `get_proposal(cid, pid) -> dict` — 없으면 404 "제안을 찾을 수 없습니다.".
- `cancel_proposal(cid, pid)` — "not_found" 404 "제안을 찾을 수 없습니다.", "not_cancelable" 400 "검토가 시작된 제안은 직접 취소할 수 없습니다. 운영자에게 연락해 주세요.".
- `mark_notices_read(uid)`.
- `update_profile(uid, org, name, phone)` — 미가입이면 403 "미가입 계정은 저장된 정보가 없습니다. 가입하면 정보를 저장할 수 있습니다.", 주최사명 400 "주최사명을 입력해 주세요(60자 이하).", 담당자 400 "담당자 이름을 입력해 주세요(20자 이하).", 연락처 400 "연락처는 010-1234-5678 형식으로 입력해 주세요.". 저장 필드는 org_name, name(=org), contact_name, contact_phone.
- `withdraw(uid, password)` — 비밀번호 401 "비밀번호가 맞지 않습니다.", 순서: 연결 끊기 → 계정 삭제 → 저장 → 세션 끊기.
- `signup(data) -> dict` — `customer_auth.validate_signup`(주입) 오류는 400, 메시지는 " ".join. 저장 후 `{"status": "pending", "message": "가입을 받았습니다. 운영자가 승인하면 로그인 후 제안을 낼 수 있습니다."}`.
- `pending_list() -> list`, `customer_account_list() -> list` — 현재 `app.py` 응답 형식 그대로. 정렬은 org_name.
- `decide(login_id, body) -> dict` — 손님 아님 404 "가입한 손님 계정이 아닙니다.", decision 없으면 400 "decision은 approve, reject, suspend, resume 중 하나여야 합니다.", 반려에 사유 없으면 400 "반려할 때는 사유를 적어 주세요. 손님에게 보입니다.". 순서: 상태 저장 → 사유 저장 → 알림 → 저장. 반환 `{"login_id", "status"}`.
- `purge_idle_guests(now) -> dict` — 미가입 중 `is_idle_guest`인 계정: 연결 끊기 → 삭제 → 세션 끊기 → 개수 셈. 저장 후 `{"removed": n, "idle_days": 180}`.

- [ ] **Step 1:** `test_accounts_app.py`에 가짜 포트로 위 각 메서드의 상태 코드와 메시지를 검사하는 테스트를 쓴다. 특히 `test_reject_needs_reason`, `test_purge_boundary`, 탈퇴 순서(연결 끊기가 계정 삭제보다 먼저 호출됨을 기록으로 확인).
- [ ] **Step 2:** RED 확인(ModuleNotFoundError).
- [ ] **Step 3:** 구현. 메시지는 `app.py`에서 그대로 복사한다.
- [ ] **Step 4:** 통과. 체크포인트.

### Task 4: 라우터, 조립, app.py 교체
**Files:** Create `it_web/routers/accounts.py`; Modify `it_web/container.py`, `it_web/app.py`.

- [ ] **Step 1:** 라우터 `build_accounts_router(*, service, auth, sessions_of_token?...)`: 권한 확인은 `auth(token, "customer")` 또는 `auth(token, "staff")`를 호출한다. 각 라우트 본문은 서비스를 호출하고 결과를 그대로 돌려준다. 응답 본문 형식은 `app.py` 현재 것과 같다.
  - 손님 본인 라우트는 `sess.user_id`와 `sess.customer_id`를 쓴다.
  - 기존 `PasswordChangeIn`, `WithdrawIn`, `ProfileIn`, `SignupIn`은 라우터 모듈로 옮긴다(Pydantic 모델).
  - `decide_customer`는 `body: dict` 그대로 받는다.
- [ ] **Step 2:** `container.build_account_service(...)`에 `users`, `save_users`(람다), `pdb`, `sessions`(dict), `save_sessions`(람다), `hasher`, `verifier`, `validate_signup`, `min_password`, `clock` 인자를 받는다.
- [ ] **Step 3:** `app.py`: 11개 라우트 본문과 `PasswordChangeIn`, `WithdrawIn`, `ProfileIn`, `SignupIn`, `_add_notice`, `GUEST_IDLE_DAYS`를 제거한다. 단 `_add_notice`를 다른 곳(`decide_customer` 외)이 쓰는지 grep으로 확인하고, 다른 쓰임이 없으면 제거한다. `CUSTOMER_STATUS`는 `my_proposal` 외에도 쓰이는지 확인하고 남긴다. `include_router(build_accounts_router(...))`를 추가한다.
- [ ] **Step 4:** `auth` 함수와 `auth(...)` 호출 방식은 그대로 둔다.
- [ ] **Step 5:** 체크포인트: 테스트 13개 파일 종료 코드 0.

### Task 5: 동등성 비교
- [ ] **Step 1:** `.superpowers/sdd/2026-11-27-accounts-hex/scenarios.py`를 만든다. 제출 경로 비교 스크립트(`.superpowers/sdd/2026-11-27-submission-hex/scenarios.py`)를 참고하되, 옛 코드 복사본은 `data/backup/pre_hex_2/` 기준으로 `old/it_web`을 만든다. 시나리오: 승인, 반려(사유 없음, 사유 있음), 정지, 재개, 알림 읽음, 손님 정보 수정(미가입 포함), 비밀번호 변경(틀림, 짧음, 맞음), 운영 비밀번호 재설정(손님 아님, 짧음, 맞음), 제안 목록·상세·취소(접수 상태, 검토 중 상태), 탈퇴(틀림, 맞음), 정리(방금 만든 계정은 0건, 가짜 시각으로 180일 넘은 계정은 제거).
- [ ] **Step 2:** 옛 코드와 새 코드에 같은 시나리오를 돌려 JSON을 비교한다. 차이는 타임스탬프와 토큰뿐이어야 한다.

### Task 6: 정리와 최종 검토
- [ ] **Step 1:** 미사용 import 확인(ast 스크립트), 금지 import 검사 통과.
- [ ] **Step 2:** 테스트 13개 파일 전체 실행.
- [ ] **Step 3:** 문서 갱신(STATE, HISTORY, 설계 문서 상태).
- [ ] **Step 4:** 독립 리뷰어(Agent, opus)에게 설계 문서, 계획, 변경 파일 목록, 이 계획의 Review Focus를 넘겨 검토를 받는다. Critical과 Important는 고치고, 나머지는 원장에 적는다.
