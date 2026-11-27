# 손님 제출 경로 헥사고날 이전 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (this session, no subagent) to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 미가입 제안, 손님 파일 업로드, 손님 행사 채팅의 제출 규칙을 HTTP, 저장소, LLM과 떼어내 순수 함수와 유스케이스로 옮긴다. 응답과 저장 결과는 바뀌지 않는다.

**Architecture:** `domain/`(순수 규칙) ← `application/`(유스케이스, 포트만 호출) ← `adapters/`(SQLite, JSON, LLM, 메모리 카운터) 및 `routers/`(FastAPI). 조립은 `container.py` 한 곳에서 한다. 의존은 바깥에서 안쪽으로만 흐른다.

**Tech Stack:** Python 3, FastAPI, pydantic, 기존 SQLite(`proposals_db.py`), 기존 JSON(`users_db.json`). 테스트는 기존처럼 파일을 직접 실행한다(`venv/bin/python it_web/tests/test_*.py`). pytest는 설치되어 있지 않다.

**Spec:** `docs/superpowers/specs/2026-11-27-submission-hex-design.md`

## Global Constraints

- 응답 본문, 상태 코드, 한국어 메시지 문자열은 현재 코드와 글자 하나까지 같아야 한다. 메시지는 `app.py`에서 옮겨 그대로 쓴다.
- `GUEST_MAX_PROPOSALS`(계정당 5), `GUEST_IP_MAX`(20), `GUEST_IP_WINDOW`(3600초), `MAX_MESSAGE_CHARS`(1000)의 값은 바꾸지 않는다.
- `domain/`과 `application/`은 `fastapi`, `sqlite3`, `anthropic`, `app`, `proposals_db`, `customer_auth`를 import하지 않는다.
- 실제 사용자 파일(`data/users_db.json`, `data/proposals.db`)은 테스트가 건드리지 않는다. 테스트는 임시 경로를 쓴다.
- 이 저장소는 git이 아니다. 설계 문서의 "커밋"은 **체크포인트**로 바꾼다: 각 작업 끝에 전체 테스트 8개를 실행하고 모두 종료 코드 0이어야 다음 작업으로 간다.
- 작업 0에서 `app.py`를 `/home/sangho/fde/it_web/data/backup/pre_hex/app.py`로 복사해 둔다(되돌리기용).

## Review Focus

1. 로그인 ID에 대문자나 앞뒤 공백이 있을 때 소문자와 공백 제거 후 같은 계정으로 본다. → 작업 5 테스트 `test_login_id_is_trimmed_and_lowercased`
2. 파일 형식이 지원되지 않거나 본문이 비어 있으면 400과 이유를 돌려주고, 제안을 저장하지 않는다. → 작업 5 테스트 `test_unsupported_file_is_rejected_without_saving`
3. 정지된 손님이 행사 채팅을 보내면 403이고, 분석기(LLM)를 부르지 않는다. → 작업 5 테스트 `test_suspended_customer_is_blocked_before_analysis`
4. 메시지가 정확히 1000자면 통과, 1001자면 400. → 작업 1 테스트 `test_message_length_boundary` (응답 문구는 작업 5에서 확인)
5. 분석기가 실패하면 제안이 저장되지 않는다. → 작업 5 테스트 `test_analyzer_failure_stores_nothing`

## File Structure

- Create: `it_web/domain/__init__.py` (빈 파일)
- Create: `it_web/domain/submission.py` — 규칙 상수와 판정 함수
- Create: `it_web/application/__init__.py` (빈 파일)
- Create: `it_web/application/submission.py` — 유스케이스 3개와 도메인 예외
- Create: `it_web/ports.py` — Protocol 정의
- Create: `it_web/adapters/__init__.py` (빈 파일)
- Create: `it_web/adapters/stores.py` — 사용자, 제안, 카운터, 분석기 어댑터(작고 응집도 높아 한 파일)
- Create: `it_web/routers/__init__.py` (빈 파일)
- Create: `it_web/routers/submission.py` — 라우트 3개(얇은 어댑터)
- Create: `it_web/container.py` — 조립 함수 `build_submission_service(...)`
- Modify: `it_web/app.py` — 세 라우트 본문 교체, `require_can_submit`, `_guest_ip_limited`, `_GUEST_IP_HITS` 제거
- Modify: `it_web/tests/test_guest.py`, `it_web/tests/test_remaining.py`, `it_web/tests/test_customer.py` — 전역 대상 참조만 어댑터 경계로 옮긴다(기대값 불변)
- Create: `it_web/tests/test_submission_domain.py` — 작업 1, 2
- Create: `it_web/tests/test_submission_app.py` — 작업 5

**설계와 다르게 정한 점 (승인 전 확인 필요):** 설계는 "유스케이스에 `Session`을 넘기지 않는다"고 했다. 그런데 `run_event_request(sess, ...)`는 세션의 대화 기록과 조회 기록을 바꾼다. 그래서 분석기 포트만 `Session` 객체를 불투명한 컨텍스트로 받는다. 유스케이스와 도메인은 `user_id`, `customer_id`, `status` 값만 쓴다.

---

### Task 0: 되돌리기용 복사본과 기준선

**Files:**
- Create: `it_web/data/backup/pre_hex/app.py` (복사본)

- [ ] **Step 1: 복사본 만들기**

Run: `mkdir -p it_web/data/backup/pre_hex && cp it_web/app.py it_web/data/backup/pre_hex/app.py`
Expected: 파일이 생긴다. `diff` 결과가 없다.

- [ ] **Step 2: 기준선 테스트**

Run: `for t in test_core test_roles test_customer test_customer_data test_customer_security test_guest test_lifecycle test_remaining; do venv/bin/python it_web/tests/$t.py >/dev/null 2>&1; echo "$t $?"; done`
Expected: 8줄 모두 `0`. 하나라도 0이 아니면 중단하고 보고한다.

---

### Task 1: 도메인 규칙

**Files:**
- Create: `it_web/domain/__init__.py`, `it_web/domain/submission.py`
- Test: `it_web/tests/test_submission_domain.py`

**Interfaces:**
- Produces:
  - `GUEST_MAX_PROPOSALS: int = 5`, `GUEST_IP_MAX: int = 20`, `GUEST_IP_WINDOW: int = 3600`, `MAX_MESSAGE_CHARS: int = 1000`
  - `guest_limit_reached(count: int) -> bool` — `count >= GUEST_MAX_PROPOSALS`
  - `ip_limit_reached(hits: list[float], now: float) -> tuple[bool, list[float]]` — 창(`GUEST_IP_WINDOW`) 밖 기록은 버린다. 한도에 찼으면 `(True, 남은 기록)`, 아니면 `now`를 더한 기록과 함께 `(False, 새 기록)`.
  - `message_too_long(text: str) -> bool` — `len(text) > MAX_MESSAGE_CHARS`
  - `submit_block_reason(status: str | None) -> str | None` — `"suspended"`, `"rejected"`, `"not_approved"` 중 하나 또는 `None`(허용). `"approved"`와 `"guest"`는 `None`.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
# it_web/tests/test_submission_domain.py
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from domain import submission as D  # noqa: E402

def test_constants_match_current_values():
    assert (D.GUEST_MAX_PROPOSALS, D.GUEST_IP_MAX, D.GUEST_IP_WINDOW, D.MAX_MESSAGE_CHARS) == (5, 20, 3600, 1000)

def test_guest_limit_boundary():
    assert D.guest_limit_reached(4) is False
    assert D.guest_limit_reached(5) is True

def test_ip_limit_window_and_boundary():
    hits = [0.0] * (D.GUEST_IP_MAX - 1)
    blocked, new = D.ip_limit_reached(hits, now=10.0)
    assert blocked is False and len(new) == D.GUEST_IP_MAX
    blocked, _ = D.ip_limit_reached(new, now=10.0)
    assert blocked is True
    blocked, new = D.ip_limit_reached([0.0] * D.GUEST_IP_MAX, now=D.GUEST_IP_WINDOW + 1)
    assert blocked is False  # 창 밖 기록은 세지 않는다

def test_message_length_boundary():
    assert D.message_too_long("가" * D.MAX_MESSAGE_CHARS) is False
    assert D.message_too_long("가" * (D.MAX_MESSAGE_CHARS + 1)) is True

def test_submit_block_reason_by_status():
    assert D.submit_block_reason("approved") is None
    assert D.submit_block_reason("guest") is None
    assert D.submit_block_reason("suspended") == "suspended"
    assert D.submit_block_reason("rejected") == "rejected"
    assert D.submit_block_reason("pending") == "not_approved"

if __name__ == "__main__":
    import traceback
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); print("통과", name)
            except Exception:
                fails += 1; print("실패", name); traceback.print_exc()
    print("모두 통과" if not fails else f"{fails}건 실패")
    sys.exit(1 if fails else 0)
```

- [ ] **Step 2: 실패 확인**

Run: `venv/bin/python it_web/tests/test_submission_domain.py`
Expected: `ModuleNotFoundError: No module named 'domain'` 또는 `domain`이 없다는 오류.

- [ ] **Step 3: `domain/submission.py` 구현**

상수는 위 Interfaces 값 그대로 둔다. 세 판정 함수는 외부 import 없이 작성한다. `submit_block_reason`은 `pending`을 포함한 그 밖의 상태를 전부 `"not_approved"`로 본다.

- [ ] **Step 4: 통과 확인**

Run: `venv/bin/python it_web/tests/test_submission_domain.py`
Expected: `모두 통과`, 종료 코드 0.

- [ ] **Step 5: 체크포인트**

Run: 작업 0의 8개 테스트 루프. Expected: 모두 `0`.

---

### Task 2: 구조 검사 테스트

**Files:**
- Modify: `it_web/tests/test_submission_domain.py` (테스트 1개 추가)

- [ ] **Step 1: 테스트 추가**

```python
import ast

FORBIDDEN = {"fastapi", "sqlite3", "anthropic", "app", "proposals_db", "customer_auth", "ports", "adapters", "routers", "container"}

def test_inner_layers_import_no_outer_modules():
    for layer in ["domain", "application"]:
        for path in (HERE.parent / layer).glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module]
                for n in names:
                    assert n.split(".")[0] not in FORBIDDEN, f"{path.name} imports {n}"
```

`application/` 폴더는 작업 5에서 만들어지므로, 이 테스트는 `glob`이 빈 결과여도 통과해야 한다. 작업 5 이후에 실제로 검사된다.

- [ ] **Step 2: 실행**

Run: `venv/bin/python it_web/tests/test_submission_domain.py`
Expected: 모두 통과. `domain/submission.py`에 금지 import가 없다.

- [ ] **Step 3: 체크포인트**

Run: 작업 0의 8개 테스트 루프. Expected: 모두 `0`.

---

### Task 3: 포트 정의

**Files:**
- Create: `it_web/ports.py`

**Interfaces:**
- Produces (모두 `typing.Protocol`):
  - `UserStore`: `get(user_id: str) -> dict | None`, `create_guest(login_id: str, password: str) -> dict` (생성된 레코드, `customer_id` 포함), `password_ok(user_id: str, password: str) -> bool`, `is_locked(user_id: str) -> int`(남은 초, 0이면 잠금 아님), `record_failure(user_id: str) -> None`, `clear_failures(user_id: str) -> None`
  - `ProposalStore`: `create(pool_user_id: str, message: str, result: dict, owner_customer_id: str | None) -> int`, `count_for_customer(customer_id: str) -> int`, `add_file_event(pool_user_id: str, proposal_id: int, filename: str, text_len: int) -> None`
  - `HitLog`: `hit(ip: str, now: float) -> bool` — 한도에 찼으면 `True`(기록하지 않음), 아니면 기록하고 `False`
  - `Analyzer`: `analyze(context: object, message: str, request_id: str) -> dict` — `context`는 `Session` 객체(불투명). 실패하면 예외를 그대로 올린다.
  - `Clock`: `now() -> float`

- [ ] **Step 1: 테스트 없이 작성(정의 파일)** — 포트는 실행 코드가 없으므로 작업 5의 가짜 구현 테스트가 검증한다. 이 작업의 확인은 import 가능 여부다.

Run: `cd it_web && ../venv/bin/python -c "import ports; print(ports.UserStore, ports.HitLog)"`
Expected: 두 클래스가 출력된다(오류 없음).

- [ ] **Step 2: 체크포인트**

Run: 작업 0의 8개 테스트 루프. Expected: 모두 `0`.

---

### Task 4: 어댑터

**Files:**
- Create: `it_web/adapters/__init__.py`, `it_web/adapters/stores.py`

**Interfaces:**
- Consumes: `ports.*`, `proposals_db as PDB`, `customer_auth as CA`
- Produces:
  - `JsonUserStore(users: dict, save: Callable[[], None])` — `users`는 `app.USERS` 딕셔너리를 그대로 받는다. `create_guest`는 `CA.new_guest_record(...)`를 쓰고 `save()`를 부른다. 나머지는 `CA`의 함수에 위임한다.
  - `SqlProposalStore(pdb_module)` — `PDB.create`, `PDB.list_for_customer`, `PDB.add_event`를 감싼다. `add_file_event`는 `PDB.add_event(pool_user_id, pid, "파일", f"{filename}에서 가져옴 · {text_len}자 사용")`과 같다.
  - `MemoryHitLog(window: int, max_hits: int)` — 내부 `dict[str, list[float]]`. `domain.submission.ip_limit_reached`를 쓴다.
  - `EventAnalyzer(run_event_request: Callable)` — `analyze`가 그 함수를 그대로 부른다.

- [ ] **Step 1: 실패하는 테스트 작성** — 파일 기반 어댑터는 작업 5와 6의 통합 테스트로 검증한다. 여기서는 `MemoryHitLog`만 단위 테스트를 추가한다. `it_web/tests/test_submission_domain.py`에 추가:

```python
from adapters.stores import MemoryHitLog  # noqa: E402

def test_memory_hit_log_counts_per_ip():
    log = MemoryHitLog(window=D.GUEST_IP_WINDOW, max_hits=2)
    assert log.hit("1.1.1.1", 0.0) is False
    assert log.hit("1.1.1.1", 1.0) is False
    assert log.hit("1.1.1.1", 2.0) is True
    assert log.hit("2.2.2.2", 2.0) is False  # 주소가 다르면 따로 센다
```

(이 테스트를 위해 `MemoryHitLog`는 `hit`가 한도 도달 시 기록하지 않는다. 위 Interfaces와 맞다.)

- [ ] **Step 2: 실패 확인**

Run: `venv/bin/python it_web/tests/test_submission_domain.py`
Expected: `adapters` 모듈이 없어 실패.

- [ ] **Step 3: 구현**

`MemoryHitLog.hit`은 `domain.submission.ip_limit_reached(self._hits.get(ip, []), now)`를 부르고, 결과 기록을 저장한다. `JsonUserStore`, `SqlProposalStore`, `EventAnalyzer`는 위 Interfaces대로 얇게 감싼다.

- [ ] **Step 4: 통과 확인**

Run: `venv/bin/python it_web/tests/test_submission_domain.py`
Expected: 모두 통과.

- [ ] **Step 5: 체크포인트**

Run: 작업 0의 8개 테스트 루프. Expected: 모두 `0`.

---

### Task 5: 유스케이스

**Files:**
- Create: `it_web/application/__init__.py`, `it_web/application/submission.py`
- Test: `it_web/tests/test_submission_app.py`

**Interfaces:**
- Consumes: `ports.*`, `domain.submission`
- Produces:
  - 예외: `class SubmissionError(Exception)` 에 `status: int`, `detail: str` 속성. 라우터가 그대로 HTTP 예외로 바꾼다.
  - `class SubmissionService(users, proposals, hits, analyzer, customer_reply: str, login_id_ok: Callable[[str], bool], min_password: int, logger=None)`
  - `submit_guest(login_id: str, password: str, message: str, ip: str) -> dict` — 응답 dict는 `app.py`의 현재 `guest_proposal` 반환값과 같은 키(`proposal_id`, `login_id`, `status`, `message`, `reply`). 처리 순서는 현재 코드와 같다: IP 제한 → 메시지 공백 → 길이 → ID 형식 → 비밀번호 길이 → 기존 ID 분기(409, 잠금 429, 비밀번호 401, 계정 한도 429) → 새 계정 생성 → 분석 → 저장.
  - `submit_file(actor: Actor, filename: str, data: bytes, extract: Callable[[str, bytes], str]) -> dict` — 처리 순서: `require_can_submit` 규칙 → 본문 추출(`ValueError`는 400) → 분석 → 저장 → 파일 이벤트. 응답은 현재 `proposal_upload`의 반환값과 같다(손님이면 `customer_view` 형태).
  - `submit_event_chat(actor: Actor, message: str, request_id: str) -> dict` — 처리 순서: `require_can_submit`(손님일 때만 적용) → 공백 → 길이 → 분석 → 저장. 손님이면 `customer_view` 형태로 돌려준다.
  - `Actor`: `dataclass(user_id: str, role: str, customer_id: str | None, status: str | None, pool_user_id: str)`. `pool_user_id`는 현재 `pool_id(sess)`와 같은 값이다.
  - `customer_view(result: dict, customer_reply: str) -> dict` — 현재 `app.customer_view`와 같은 로직을 이 파일로 옮긴다.

- [ ] **Step 1: 실패하는 테스트 작성**

`it_web/tests/test_submission_app.py`에 가짜 포트(메모리 구현)를 두고 다음 테스트를 쓴다. 각 테스트의 기대값은 현재 `app.py` 동작에서 가져온다.

```python
# 가짜 구현: FakeUsers, FakeProposals, FakeHits, FakeAnalyzer (dict와 list로 저장, analyze는 호출 횟수를 센다)
# 서비스 생성: SubmissionService(users, proposals, hits, analyzer, customer_reply="제안을 접수했습니다. 운영자가 검토한 뒤 연락드리겠습니다.", login_id_ok=CA.LOGIN_ID_RE.match, min_password=8)

def test_login_id_is_trimmed_and_lowercased():          # 리뷰 1
    # submit_guest(" Abc_01 ", "password-1", "공연 제안", "1.1.1.1") 후
    # users.get("abc_01")가 존재하고 kind == "guest"
    ...

def test_unsupported_file_is_rejected_without_saving():  # 리뷰 2
    # extract가 ValueError("지원하지 않는 형식입니다.")를 던지게 하면
    # SubmissionError.status == 400, proposals.count == 0

def test_suspended_customer_is_blocked_before_analysis():  # 리뷰 3
    # status "suspended" 손님의 submit_event_chat -> SubmissionError.status == 403
    # analyzer.calls == 0

def test_analyzer_failure_stores_nothing():             # 리뷰 5
    # analyzer.analyze가 RuntimeError를 던지면 예외가 그대로 올라오고 proposals.count == 0

def test_guest_limit_message_and_status():
    # 계정 제안 5건 뒤 submit_guest -> status 429, detail == "이 ID로 낼 수 있는 제안 수를 넘었습니다."

def test_ip_limit_message_and_status():
    # hits를 20건 채운 뒤 submit_guest -> status 429, detail은 "잠시 후 다시 시도해 주세요. 한 시간에 보낼 수 있는 미가입 제안 수를 넘었습니다."

def test_chat_message_length_message():                 # 리뷰 4 응답 문구
    # 1001자 -> status 400, detail == "메시지는 1000자 이하로 입력해 주세요."
```

`test_submission_app.py`에도 `main()` 실행 블록을 `test_submission_domain.py`와 같은 형태로 둔다.

- [ ] **Step 2: 실패 확인**

Run: `venv/bin/python it_web/tests/test_submission_app.py`
Expected: `application` 모듈이 없어 실패.

- [ ] **Step 3: `application/submission.py` 구현**

위 Interfaces의 처리 순서를 그대로 따른다. 메시지 문자열은 `app.py` 현재 문자열을 그대로 복사한다. 도메인 판정 함수만 호출하고, 규칙을 직접 쓰지 않는다. `submit_block_reason`의 결과를 다음 메시지로 바꾼다. `"suspended"`는 "이용이 일시 정지되었습니다. 운영팀에 연락해 주세요.", `"rejected"`는 "가입이 반려되어 제안을 낼 수 없습니다. 반려 사유는 화면에서 확인해 주세요.", `"not_approved"`는 "승인 후 제안을 낼 수 있습니다. 승인 대기 중이면 운영자가 확인할 때까지 기다려 주세요." 상태 코드는 모두 403이다.

- [ ] **Step 4: 통과 확인**

Run: `venv/bin/python it_web/tests/test_submission_app.py && venv/bin/python it_web/tests/test_submission_domain.py`
Expected: 두 파일 모두 `모두 통과`.

- [ ] **Step 5: 체크포인트**

Run: 작업 0의 8개 테스트 루프. Expected: 모두 `0`. (`app.py`는 아직 바뀌지 않았으므로 기존 테스트는 그대로 통과해야 한다.)

---

### Task 6: 라우터와 조립, app.py 교체

**Files:**
- Create: `it_web/routers/__init__.py`, `it_web/routers/submission.py`, `it_web/container.py`
- Modify: `it_web/app.py` (세 라우트 본문, `require_can_submit`, `_guest_ip_limited`, `_GUEST_IP_HITS`, `GUEST_IP_*`, `GuestProposalIn`은 라우터로 옮기거나 `app.py`에 그대로 두고 import)
- Modify: `it_web/tests/test_customer.py:90`, `it_web/tests/test_guest.py:46`, `it_web/tests/test_remaining.py:56,114`

**Interfaces:**
- Consumes: `application.submission.SubmissionService`, `adapters.stores.*`
- Produces: `container.build_submission_service(users: dict, save_users, pdb, hits, run_event_request, extract_text, customer_reply, login_id_ok, min_password) -> SubmissionService`. `app.py`이 한 번 호출해서 `SUBMISSION = build_submission_service(...)`를 만든다.
- 라우터: `router = APIRouter()`에 `POST /api/guest/proposal`, `POST /api/proposals/upload`, `POST /api/chat`(domain=event일 때만 서비스 호출, 그 밖의 도메인은 기존 `chat` 본문 그대로). `app.py`는 `app.include_router(router)`한다. 라우터는 `SUBMISSION`에 접근하지 않고 `request.app.state.submission`으로 받는다. `app.state.submission`에 조립 결과를 넣는다.

**주의(중요):** `/api/chat`은 IT 문의와 행사 제안을 한 함수가 나눠 처리한다. IT 분기 본문은 `app.py`에 그대로 두고, 행사 분기만 서비스를 부른다. 라우트를 옮길 때 `chat`의 정확한 순서(세션 확인 → 행사면 제출 확인 → 메시지 공백 → 길이 → 도메인 확인 → 손님 도메인 확인 → 분석)를 유지한다. 이 순서 때문에 `domain="it"`과 손님 세션은 403이 나고, 행사 분기는 제출 확인이 먼저다.

- [ ] **Step 1: 테스트 대상 옮기기 (먼저 실패 확인)**

`test_guest.py`의 `cleanup()`에서 `A._GUEST_IP_HITS.clear()`를 `A.app.state.submission` 쪽 카운터를 비우는 코드로 바꾼다. `test_remaining.py:56,114`도 같은 방식으로 바꾼다. `test_customer.py:90`의 `A.require_can_submit(A.get_session(token)) is None`은 `A.SUBMISSION.require_actor(...)`가 없으므로, 대신 `A.get_session(token)`의 손님 상태를 `A.USERS`로 확인하는 검사로 바꾼다. 기대값(통과)은 같다.

Run: `venv/bin/python it_web/tests/test_guest.py`
Expected: `A._GUEST_IP_HITS`가 없다는 오류로 실패한다(아직 app.py를 안 바꿨으므로 구현 전 상태에서 실패가 맞다).

- [ ] **Step 2: 라우터, 조립, app.py 교체**

- `routers/submission.py`에 세 라우트를 옮긴다. 본문은 서비스를 부르고, `SubmissionError`는 `HTTPException(status_code=e.status, detail=e.detail)`로 바꾼다.
- `container.py`에서 `build_submission_service`를 구현한다(Interfaces 그대로).
- `app.py`에서 `require_can_submit`, `_guest_ip_limited`, `_GUEST_IP_HITS`, `GUEST_IP_WINDOW`, `GUEST_IP_MAX`를 지운다. `guest_proposal`, `proposal_upload`의 본문을 지우고 라우터로 옮긴다. `chat`의 행사 분기 본문도 서비스 호출로 바꾼다.
- `app.py` 끝에서 `app.state.submission = build_submission_service(...)`를 호출하고 `app.include_router(router)`한다.
- `customer_view`, `CUSTOMER_REPLY`는 `application`으로 옮기고, `app.py`의 나머지 코드(평가, 운영 기능)가 쓰면 `from application.submission import customer_view` 한 줄로 둔다.

- [ ] **Step 3: 통과 확인**

Run: 작업 0의 8개 테스트 루프. Expected: 모두 `0`. 특히 `test_guest`, `test_remaining`(업로드, IP 제한), `test_customer_security`(허용 경로 목록), `test_customer_data`가 통과해야 한다.

- [ ] **Step 4: 응답 동일성 확인**

Run: 임시 DB와 가짜 분석기로 세 경로의 응답 JSON을 `pre_hex/app.py` 복사본과 현재 코드에서 각각 뽑아 비교한다. 비교 스크립트는 scratchpad에 둔다. 차이는 `proposal_id`와 `request_id`뿐이어야 한다.
Expected: 차이가 위 두 키 말고는 없다. 다르면 중단하고 보고한다.

- [ ] **Step 5: 체크포인트**

Run: 작업 0의 8개 테스트 루프. Expected: 모두 `0`.

---

### Task 7: 정리와 최종 검증

**Files:**
- Modify: `it_web/app.py` (남은 죽은 import, 미사용 상수)
- Modify: `docs/STATE.md`, `docs/HISTORY.md`, `docs/superpowers/specs/2026-11-27-submission-hex-design.md`(상태를 "구현 완료"로)

- [ ] **Step 1: 죽은 코드 찾기**

Run: `venv/bin/python -m pyflakes it_web/app.py it_web/routers it_web/application it_web/adapters it_web/domain it_web/container.py 2>/dev/null || venv/bin/python -m py_compile it_web/app.py it_web/routers/submission.py it_web/application/submission.py`
Expected: 오류가 없다. pyflakes가 없으면 py_compile 결과만 본다. 미사용 import는 지운다.

- [ ] **Step 2: 전체 테스트 (최종)**

Run: 작업 0의 8개 테스트 루프에 `test_submission_domain`, `test_submission_app`을 더한다.
Expected: 10개 모두 `0`.

- [ ] **Step 3: 구조 검사 확인**

Run: `venv/bin/python it_web/tests/test_submission_domain.py`
Expected: `test_inner_layers_import_no_outer_modules`가 `application/`까지 검사해서 통과한다.

- [ ] **Step 4: app.py 줄 수 확인**

Run: `wc -l it_web/app.py it_web/data/backup/pre_hex/app.py`
Expected: 두 줄 수를 보고한다(완료 기준 아님, 결과 보고용).

- [ ] **Step 5: 문서 갱신**

`docs/STATE.md`(지금 하는 일과 다음 할 일: 아키텍처 항목 완료, 실행 방법에 새 테스트 2개 추가), `docs/HISTORY.md`(날짜, 한 일, 결정: 설계와 다르게 한 점 두 가지 — 분석기 포트가 Session을 불투명하게 받음, 체크포인트 대신 git 커밋 없음), `docs/SPEC.md`(아키텍처 완료 기준은 SPEC에 없으므로 범위 한 줄만 추가).

- [ ] **Step 6: 최종 보고**

완료한 것, 검증 결과(10개 테스트 종료 코드), 응답 동일성 비교 결과, 설계와 다르게 한 점, 남은 것(나머지 기능 이전은 다음 단계)을 보고한다. 브라우저 점검은 하지 않았다고 명시한다.
