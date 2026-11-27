"""제출 유스케이스 검사. 가짜 저장소와 가짜 분석기를 쓴다. LLM과 실제 파일을 건드리지 않는다.

실행: venv/bin/python it_web/tests/test_submission_app.py
"""

import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.adapters.outbound.repositories import customer_auth as CA  # noqa: E402
from apps.event_desk.adapters.outbound.repositories.stores import MemoryQuotaGate  # noqa: E402
from apps.event_desk.app.use_cases.interactor import submission as S  # noqa: E402

REPLY = "제안을 접수했습니다. 운영자가 검토한 뒤 연락드리겠습니다."


class FakeUsers:
    def __init__(self, users=None):
        self.users = dict(users or {})
        self.failures = []
        self.cleared = []

    def get(self, user_id):
        return self.users.get(user_id)

    def create_guest(self, login_id, password):
        self.users[login_id] = {"role": "customer", "customer_id": "G-" + login_id.upper(), "kind": "guest",
                                "status": "guest", "password": password}
        return self.users[login_id]

    def password_ok(self, user_id, password):
        return self.users[user_id].get("password") == password

    def is_locked(self, user_id):
        return 0

    def record_failure(self, user_id):
        self.failures.append(user_id)

    def clear_failures(self, user_id):
        self.cleared.append(user_id)


class FakeProposals:
    def __init__(self):
        self.rows = []
        self.events = []

    def create(self, pool_user_id, message, result, owner_customer_id):
        self.rows.append({"pool": pool_user_id, "message": message, "owner": owner_customer_id})
        return len(self.rows)

    def count_for_customer(self, customer_id):
        return sum(1 for r in self.rows if r["owner"] == customer_id)

    def add_file_event(self, pool_user_id, proposal_id, filename, text_len):
        self.events.append((proposal_id, filename, text_len))


class FakeHits:
    def __init__(self, used=0):
        self.used = used

    def hit(self, ip, now):
        if self.used >= 20:
            return True
        self.used += 1
        return False


class FakeAnalyzer:
    def __init__(self, fail=None):
        self.calls = []
        self.fail = fail

    def analyze(self, actor, message, request_id):
        self.calls.append(actor)
        if self.fail:
            raise self.fail
        return {"label": "공연", "reply": "충돌 있음", "extraction": {"장소": "대강당"},
                "checks": [{"구분": "위반"}], "scores": {"계획완성도": 2}}


def make(users=None, proposals=None, hits=None, analyzer=None):
    return S.SubmissionService(
        users=users or FakeUsers(), proposals=proposals or FakeProposals(), hits=hits or FakeHits(),
        quota=MemoryQuotaGate(),
        analyzer=analyzer or FakeAnalyzer(), customer_reply=lambda: REPLY,
        login_id_ok=lambda s: bool(CA.LOGIN_ID_RE.match(s)), min_password=CA.MIN_PASSWORD,
        agency_pool_id="1", clock=lambda: 0.0,
    )


def approved_actor(status="approved", customer_id="C-1"):
    return S.Actor(user_id="u1", role="customer", customer_id=customer_id, status=status, pool_user_id="1")


def expect_error(fn, status, detail=None):
    try:
        fn()
    except S.SubmissionError as e:
        assert e.status == status, (e.status, e.detail)
        if detail is not None:
            assert e.detail == detail, e.detail
        return
    raise AssertionError(f"SubmissionError({status}) expected")


def test_guest_happy_path_returns_app_shape():
    svc = make()
    body = svc.submit_guest("guest_a", "password-1", "12월 공연 제안", "1.1.1.1")
    assert set(body) == {"proposal_id", "login_id", "status", "message", "reply"}
    assert body["status"] == "접수됨" and body["reply"] == REPLY and body["login_id"] == "guest_a"


def test_login_id_is_trimmed_and_lowercased():          # 리뷰 1
    users = FakeUsers()
    svc = make(users=users)
    svc.submit_guest(" Abc_01 ", "password-1", "공연 제안", "1.1.1.1")
    assert "abc_01" in users.users and users.users["abc_01"]["kind"] == "guest"


def test_unsupported_file_is_rejected_without_saving():  # 리뷰 2
    proposals = FakeProposals()
    svc = make(proposals=proposals)

    def extract(name, data):
        raise ValueError("지원하지 않는 형식입니다.")

    expect_error(lambda: svc.submit_file(approved_actor(), "a.hwp", b"x", extract), 400, "지원하지 않는 형식입니다.")
    assert proposals.rows == []


def test_suspended_customer_is_blocked_before_analysis():  # 리뷰 3
    analyzer = FakeAnalyzer()
    svc = make(analyzer=analyzer)
    expect_error(lambda: svc.submit_event_chat(approved_actor(status="suspended"), "공연 제안", "r1"), 403)
    assert analyzer.calls == []


def test_analyzer_failure_stores_nothing():             # 리뷰 5
    proposals = FakeProposals()
    svc = make(proposals=proposals, analyzer=FakeAnalyzer(fail=RuntimeError("boom")))
    try:
        svc.submit_event_chat(approved_actor(), "공연 제안", "r1")
    except RuntimeError:
        pass
    else:
        raise AssertionError("분석기 예외가 올라와야 한다")
    assert proposals.rows == []


def test_guest_limit_message_and_status():
    users = FakeUsers({"guest_b": {"role": "customer", "customer_id": "G-B", "kind": "guest",
                                   "status": "guest", "password": "password-1"}})
    proposals = FakeProposals()
    proposals.rows = [{"pool": "1", "message": "x", "owner": "G-B"}] * CA.GUEST_MAX_PROPOSALS
    svc = make(users=users, proposals=proposals)
    expect_error(lambda: svc.submit_guest("guest_b", "password-1", "공연", "1.1.1.1"), 429,
                 "이 ID로 낼 수 있는 제안 수를 넘었습니다.")


def test_ip_limit_message_and_status():
    svc = make(hits=FakeHits(used=20))
    expect_error(lambda: svc.submit_guest("guest_c", "password-1", "공연", "1.1.1.1"), 429,
                 "잠시 후 다시 시도해 주세요. 한 시간에 보낼 수 있는 미가입 제안 수를 넘었습니다.")


def test_chat_message_length_message():                 # 리뷰 4 응답 문구
    svc = make()
    expect_error(lambda: svc.submit_event_chat(approved_actor(), "가" * 1001, "r1"), 400,
                 "메시지는 1000자 이하로 입력해 주세요.")


def test_message_at_limit_passes():                     # 리뷰 4 경계
    svc = make()
    body = svc.submit_event_chat(approved_actor(), "가" * 1000, "r1")
    assert body["label"] == "공연"


def test_pending_customer_cannot_submit_chat():
    expect_error(lambda: make().submit_event_chat(approved_actor(status="pending"), "공연", "r1"), 403)


def guest_actor(customer_id="G-X", ip="1.1.1.1"):
    return S.Actor(user_id="gx", role="customer", customer_id=customer_id, status="guest", pool_user_id="1", ip=ip)


def test_guest_chat_limit_is_enforced_in_service():      # 채팅 우회 회귀
    proposals = FakeProposals()
    svc = make(proposals=proposals)
    for _ in range(CA.GUEST_MAX_PROPOSALS):
        svc.submit_event_chat(guest_actor(), "12월 공연", "r1")
    expect_error(lambda: svc.submit_event_chat(guest_actor(), "12월 공연", "r1"), 429,
                 "이 ID로 낼 수 있는 제안 수를 넘었습니다.")
    assert len(proposals.rows) == CA.GUEST_MAX_PROPOSALS


def test_guest_file_ip_limit_is_enforced_in_service():
    svc = make(hits=FakeHits(used=20))
    expect_error(lambda: svc.submit_file(guest_actor(), "a.txt", b"x", lambda n, d: "공연 제안"), 429,
                 "잠시 후 다시 시도해 주세요. 한 시간에 보낼 수 있는 미가입 제안 수를 넘었습니다.")


def test_analysis_failure_keeps_the_new_guest_account():  # 리뷰 6: 분석 실패 후 계정은 남는다(기존 동작)
    users = FakeUsers()
    svc = make(users=users, analyzer=FakeAnalyzer(fail=RuntimeError("boom")))
    try:
        svc.submit_guest("guest_fail", "password-1", "공연 제안", "1.1.1.1")
    except RuntimeError:
        pass
    assert "guest_fail" in users.users


def test_concurrent_guest_chats_respect_the_account_limit():  # 동시성: 예약 게이트
    import threading
    import time as _t

    class SlowAnalyzer(FakeAnalyzer):
        def analyze(self, actor, message, request_id):
            _t.sleep(0.05)  # 분석이 도는 동안 다른 요청이 들어오게 한다
            return super().analyze(actor, message, request_id)

    proposals = FakeProposals()
    svc = make(proposals=proposals, analyzer=SlowAnalyzer())
    n = 20
    barrier = threading.Barrier(n)
    outcomes = []
    lock = threading.Lock()

    def worker():
        barrier.wait()
        try:
            svc.submit_event_chat(guest_actor("G-RACE"), "12월 공연", "r")
            res = 200
        except S.SubmissionError as e:
            res = e.status
        with lock:
            outcomes.append(res)

    threads = [threading.Thread(target=worker) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert outcomes.count(200) == CA.GUEST_MAX_PROPOSALS, sorted(outcomes)
    assert outcomes.count(429) == n - CA.GUEST_MAX_PROPOSALS, sorted(outcomes)
    assert len(proposals.rows) == CA.GUEST_MAX_PROPOSALS


def test_failed_analysis_releases_the_reserved_slot():
    proposals = FakeProposals()
    analyzer = FakeAnalyzer(fail=RuntimeError("boom"))
    svc = make(proposals=proposals, analyzer=analyzer)
    for _ in range(CA.GUEST_MAX_PROPOSALS + 2):
        try:
            svc.submit_event_chat(guest_actor("G-REL"), "12월 공연", "r")
        except RuntimeError:
            pass  # 예약이 새지 않았다면 여섯 번째부터 429가 나야 한다
    assert len(analyzer.calls) == CA.GUEST_MAX_PROPOSALS + 2
    assert proposals.rows == []


def main() -> int:
    fails = 0
    for name, fn in [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]:
        try:
            fn()
            print("통과", name)
        except Exception:
            fails += 1
            print("실패", name)
            traceback.print_exc()
    print("모두 통과" if not fails else f"{fails}건 실패")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
