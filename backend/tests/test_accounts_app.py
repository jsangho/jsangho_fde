"""손님 계정 유스케이스와 어댑터 검사. 가짜 장부, 가짜 제안 기록, 가짜 세션 표를 쓴다.

실행: venv/bin/python it_web/tests/test_accounts_app.py
"""

import re
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.adapters.outbound.repositories.accounts import JsonAccountBook, SessionTableAdapter  # noqa: E402
from apps.event_desk.app.use_cases.interactor.accounts import AccountError, AccountService  # noqa: E402
from apps.event_desk.domain.entities import accounts as DA  # noqa: E402

EPOCH = "1970-01-01T00:00:00+00:00"  # 시간대와 무관하게 0초가 되도록 UTC를 명시한다
LOG: list = []  # 모든 가짜 포트가 호출 순서를 여기에 남긴다

PHONE = re.compile(r"^010-\d{4}-\d{4}$")
STATUS_NAMES = {"접수": "접수됨", "검토 중": "검토 중", "조건 확인 완료": "검토 중", "확정": "확정", "보류": "보류", "반려": "반려"}


class FakeBook:
    def __init__(self, users, role_of=None):
        self.users = users
        self.calls = LOG
        self._role = role_of or (lambda uid: self.users.get(uid, {}).get("role", "staff"))

    def get(self, uid): return self.users.get(uid)
    def ids(self): return set(self.users)
    def put(self, uid, rec): self.users[uid] = rec; self.calls.append(("put", uid))
    def role(self, uid): return self._role(uid)
    def customer_accounts(self): return [(u, r) for u, r in self.users.items() if self.role(u) == "customer" and r.get("kind") != "guest"]
    def pending_customers(self): return [(u, r) for u, r in self.users.items() if self.role(u) == "customer" and r.get("status") == "pending"]
    def guest_accounts(self): return [(u, r) for u, r in self.users.items() if self.role(u) == "customer" and r.get("kind") == "guest"]
    def set_fields(self, uid, fields): self.users[uid].update(fields)
    def add_notice(self, uid, text, at, keep): self.calls.append(("notice", uid, text)); self.users[uid].setdefault("notices", []).append({"text": text})
    def mark_notices_read(self, uid): self.calls.append(("read", uid))
    def remove(self, uid): self.calls.append(("remove", uid)); self.users.pop(uid, None)
    def save(self): self.calls.append(("save",))


class FakeLinks:
    def __init__(self, rows=None):
        self.rows = rows or []
        self.calls = LOG
    def list_for_customer(self, cid): return [r for r in self.rows if r.get("owner") == cid]
    def get_for_customer(self, cid, pid):
        return next((r for r in self.rows if r["id"] == pid and r.get("owner") == cid), None)
    def cancel_for_customer(self, cid, pid):
        r = self.get_for_customer(cid, pid)
        if r is None: return "not_found"
        if r["status"] != "접수": return "not_cancelable"
        self.rows.remove(r); return "ok"
    def customer_notices(self, pid): return []
    def detach_owner(self, cid): self.calls.append(("detach", cid)); return 1
    def last_activity(self, cid): return None


class FakeSessions:
    def __init__(self): self.calls = LOG
    def drop_user(self, uid, keep_token=None): self.calls.append(("drop", uid, keep_token))


def make(users=None, links=None, sessions=None):
    LOG.clear()
    book = FakeBook(users or {})
    links = links or FakeLinks()
    sessions = sessions or FakeSessions()
    svc = AccountService(
        book=book, links=links, sessions=sessions,
        hasher=lambda p: "H:" + p, verifier=lambda p, h: h == "H:" + p,
        validate_signup=lambda data, ids: (data, []), new_customer_record=lambda c, now: {"status": "pending", "created_at": now},
        phone_ok=lambda p: bool(PHONE.match(p)), min_password=8,
        now_iso=lambda: "2026-11-27T10:00", now_sec=lambda: "2026-11-27T10:00:00", now_ts=lambda: 180 * 86400.0,
    )
    return svc, book, links, sessions


def expect(fn, status, detail=None):
    try:
        fn()
    except AccountError as e:
        assert e.status == status, (e.status, e.detail)
        if detail is not None:
            assert e.detail == detail, e.detail
        return
    raise AssertionError(f"AccountError({status}) expected")


def cust(status="approved", **extra):
    rec = {"role": "customer", "customer_id": "C-1", "status": status, "org_name": "가나",
           "contact_name": "홍", "contact_phone": "010-1111-2222", "password_hash": "H:old-pass-1", "kind": "member"}
    rec.update(extra)
    return rec


def test_transition_table():  # 리뷰 1: 결정별 새 상태(현재 동작 유지)
    svc, book, _, _ = make({"u1": cust("pending")})
    assert svc.decide("u1", {"decision": "approve"}) == {"login_id": "u1", "status": "approved"}
    assert svc.decide("u1", {"decision": "suspend", "reason": "확인"})["status"] == "suspended"
    assert svc.decide("u1", {"decision": "resume"})["status"] == "approved"
    expect(lambda: svc.decide("u1", {"decision": "bogus"}), 400,
           "decision은 approve, reject, suspend, resume 중 하나여야 합니다.")


def test_decision_has_no_state_check_today():  # 리뷰 4: 허용되지 않는 전이도 기존처럼 바뀐다(규칙 추가는 범위 밖)
    svc, book, _, _ = make({"u1": cust("rejected")})
    assert svc.decide("u1", {"decision": "resume"})["status"] == "approved"
    svc2, book2, _, _ = make({"u2": cust("pending")})
    assert svc2.decide("u2", {"decision": "resume"})["status"] == "approved"


def test_reject_needs_reason():  # 리뷰 2
    svc, book, _, _ = make({"u1": cust("pending")})
    expect(lambda: svc.decide("u1", {"decision": "reject", "reason": "  "}), 400,
           "반려할 때는 사유를 적어 주세요. 손님에게 보입니다.")
    assert book.users["u1"]["status"] == "pending"  # 실패하면 상태를 바꾸지 않는다
    assert svc.decide("u1", {"decision": "suspend"})["status"] == "suspended"  # 정지는 사유 없이 된다


def test_decide_notice_and_reason_storage():
    svc, book, _, _ = make({"u1": cust("approved")})
    svc.decide("u1", {"decision": "reject", "reason": "서류"})
    assert book.users["u1"]["decision_reason"] == "서류"
    assert ("notice", "u1", "가입이 반려되었습니다. 사유: 서류") in book.calls
    svc.decide("u1", {"decision": "approve"})
    assert book.users["u1"]["decision_reason"] == ""


def test_decide_on_unknown_or_guest_is_404():
    svc, _, _, _ = make({"g1": cust("guest", kind="guest")})
    expect(lambda: svc.decide("nobody", {"decision": "approve"}), 404, "가입한 손님 계정이 아닙니다.")
    expect(lambda: svc.decide("g1", {"decision": "approve"}), 404, "가입한 손님 계정이 아닙니다.")


def test_purge_boundary():  # 리뷰 3: 서비스 수준
    day = 86400
    users = {"g_old": {"role": "customer", "kind": "guest", "customer_id": "G-1", "created_at": EPOCH},
             "g_new": {"role": "customer", "kind": "guest", "customer_id": "G-2", "created_at": "2026-11-20T00:00:00+00:00"}}
    svc, book, links, sessions = make(users)
    # 현재 시각을 180일 + 1초로 맞춘다: 1970년 가입은 정리, 2026년 가입은 남김
    svc._now_ts = lambda: 180 * day + 1.0
    res = svc.purge_idle_guests()
    assert res == {"removed": 1, "idle_days": 180}, res
    assert "g_old" not in book.users and "g_new" in book.users


def test_purge_keeps_exact_boundary_account():
    users = {"g": {"role": "customer", "kind": "guest", "customer_id": "G-3", "created_at": EPOCH}}
    svc, book, _, _ = make(users)
    svc._now_ts = lambda: 180 * 86400.0  # 경계 정확히
    assert svc.purge_idle_guests()["removed"] == 0
    assert "g" in book.users


def test_withdraw_detaches_before_removing():  # 리뷰 3: 순서까지 검사
    svc, book, links, sessions = make({"u1": cust()})
    expect(lambda: svc.withdraw("u1", "wrong-pass"), 401, "비밀번호가 맞지 않습니다.")
    assert LOG == []  # 비밀번호가 틀리면 아무것도 지우지 않는다
    svc.withdraw("u1", "old-pass-1")
    assert LOG == [("detach", "C-1"), ("remove", "u1"), ("save",), ("drop", "u1", None)], LOG


def test_change_password_keeps_current_token():  # 리뷰 5
    svc, book, _, sessions = make({"u1": cust()})
    expect(lambda: svc.change_password("u1", "bad-old-1", "new-pass-1", "tok"), 401, "현재 비밀번호가 맞지 않습니다.")
    expect(lambda: svc.change_password("u1", "old-pass-1", "short", "tok"), 400, "새 비밀번호는 8자 이상이어야 합니다.")
    svc.change_password("u1", "old-pass-1", "new-pass-1", "tok")
    assert book.users["u1"]["password_hash"] == "H:new-pass-1"
    assert sessions.calls[-1] == ("drop", "u1", "tok")


def test_reset_password_role_and_length():
    svc, book, _, sessions = make({"u1": cust(), "s1": {"role": "staff"}})
    expect(lambda: svc.reset_password("s1", "new-pass-1"), 404, "손님 계정이 아닙니다.")
    expect(lambda: svc.reset_password("u1", "x"), 400, "비밀번호는 8자 이상이어야 합니다.")
    svc.reset_password("u1", "new-pass-1")
    assert sessions.calls[-1] == ("drop", "u1", None)


def test_profile_guest_is_403_and_validation():
    svc, book, _, _ = make({"g": cust(kind="guest"), "u1": cust()})
    expect(lambda: svc.update_profile("g", "a", "b", "010-1234-5678"), 403,
           "미가입 계정은 저장된 정보가 없습니다. 가입하면 정보를 저장할 수 있습니다.")
    expect(lambda: svc.update_profile("u1", "가나", "홍", "0101"), 400, "연락처는 010-1234-5678 형식으로 입력해 주세요.")
    svc.update_profile("u1", " 새회사 ", "김", "010-9999-8888")
    assert book.users["u1"]["org_name"] == "새회사" and book.users["u1"]["name"] == "새회사"


def test_cancel_messages():
    rows = [{"id": 1, "owner": "C-1", "status": "접수", "message": "m", "label": "공연", "result": {}, "created_at": 1, "updated_at": 1},
            {"id": 2, "owner": "C-1", "status": "검토 중", "message": "m", "label": "공연", "result": {}, "created_at": 1, "updated_at": 1}]
    svc, _, links, _ = make({"u1": cust()}, links=FakeLinks(rows))
    expect(lambda: svc.cancel_proposal("C-1", 9), 404, "제안을 찾을 수 없습니다.")
    expect(lambda: svc.cancel_proposal("C-1", 2), 400, "검토가 시작된 제안은 직접 취소할 수 없습니다. 운영자에게 연락해 주세요.")
    svc.cancel_proposal("C-1", 1)
    assert [r["id"] for r in links.rows] == [2]


def test_signup_pending_and_validation_errors():
    svc, book, _, _ = make({})
    body = svc.signup({"login_id": "new1"})
    assert body["status"] == "pending" and "new1" in book.users
    svc2, _, _, _ = make({})
    svc2._validate_signup = lambda data, ids: (data, ["비밀번호는 8자 이상이어야 합니다."])
    expect(lambda: svc2.signup({}), 400, "비밀번호는 8자 이상이어야 합니다.")


def test_adapters_cap_notices_and_keep_token():  # 어댑터 검사
    users = {"u1": {"notices": []}}
    book = JsonAccountBook(users, save=lambda: None, role_of=lambda uid: "customer")
    for i in range(DA.NOTICE_LIMIT + 5):
        book.add_notice("u1", f"n{i}", "t", DA.NOTICE_LIMIT)
    assert len(users["u1"]["notices"]) == DA.NOTICE_LIMIT
    assert users["u1"]["notices"][-1]["text"] == f"n{DA.NOTICE_LIMIT + 4}"

    class S:
        def __init__(self, uid): self.user_id = uid
    saved = []
    table = {"t1": S("u1"), "t2": S("u1"), "t3": S("u2")}
    SessionTableAdapter(table, lambda: saved.append(1)).drop_user("u1", keep_token="t1")
    assert set(table) == {"t1", "t3"} and saved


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
