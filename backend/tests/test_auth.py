"""로그인과 세션 규칙, 유스케이스 검사. 가짜 포트를 쓴다.

실행: venv/bin/python it_web/tests/test_auth.py
"""

import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.app.use_cases.interactor.auth import AuthError, AuthService  # noqa: E402
from apps.event_desk.domain.entities import auth as DA  # noqa: E402


def test_role_defaults_and_bounds():  # 리뷰 1
    assert DA.role_of_record({"role": "customer"}) == "customer"
    assert DA.role_of_record({}) == "staff"
    assert DA.role_of_record({"role": "hacker"}) == "staff"


def test_expiry_boundary_and_lock_minutes():
    assert DA.is_expired(0, DA.SESSION_IDLE_SECONDS) is False
    assert DA.is_expired(0, DA.SESSION_IDLE_SECONDS + 1) is True
    assert DA.lock_minutes(0) == 1 and DA.lock_minutes(899) == 15 and DA.lock_minutes(900) == 16


class Rec:
    def __init__(self, uid, role="staff", status="approved"):
        self.user_id = uid
        self.last_seen = 0.0


class FakeBook:
    def __init__(self, users): self.users = users
    def get(self, uid): return self.users.get(uid)
    def role(self, uid): return self.users.get(uid, {}).get("role", "staff")


class FakeGuard:
    def __init__(self): self.fails = []; self.locked = 0
    def is_locked(self, uid): return self.locked
    def record_failure(self, uid): self.fails.append(uid)
    def clear_failures(self, uid): self.fails.append(("clear", uid))


class FakeRegistry:
    def __init__(self): self.items = {}; self.saves = 0
    def create(self, uid):
        self.items["t1"] = Rec(uid)
        return "t1", self.items["t1"]
    def get(self, token): return self.items.get(token)
    def drop(self, token): self.items.pop(token, None)
    def save(self): self.saves += 1


def make(users=None, now=0.0):
    users = users or {"1": {"password_hash": "H", "role": "staff"}, "n": {"password_hash": ""}}
    reg = FakeRegistry()
    guard = FakeGuard()
    t = {"now": now}
    svc = AuthService(book=FakeBook(users), guard=guard, registry=reg, verify=lambda p, h: p == "ok",
                      clock=lambda: t["now"])
    return svc, reg, guard, t


def expect(fn, status, detail):
    try:
        fn()
    except AuthError as e:
        assert (e.status, e.detail) == (status, detail), (e.status, e.detail)
        return
    raise AssertionError("AuthError expected")


def test_login_error_order_and_messages():
    svc, reg, guard, _ = make()
    expect(lambda: svc.login("nobody", "ok"), 401, DA.BAD_LOGIN)
    guard.locked = 60
    expect(lambda: svc.login("1", "ok"), 429, "로그인 실패가 많아 2분 뒤에 다시 시도해 주세요.")
    guard.locked = 0
    expect(lambda: svc.login("n", "ok"), 409, DA.NOT_SET)
    expect(lambda: svc.login("1", "bad"), 401, DA.BAD_LOGIN)
    assert guard.fails == ["1"]
    token, sess = svc.login(" 1 ", "ok")
    assert token == "t1" and guard.fails[-1] == ("clear", "1")


def test_session_expires_and_touch_updates_last_seen():  # 리뷰 2
    svc, reg, _, t = make()
    token, sess = svc.login("1", "ok")
    t["now"] = 100.0
    assert svc.session(token).last_seen == 100.0
    t["now"] = 100.0 + DA.SESSION_IDLE_SECONDS + 1
    expect(lambda: svc.session(token), 401, DA.EXPIRED)
    assert token not in reg.items and reg.saves >= 1
    expect(lambda: svc.session(token), 401, DA.NO_LOGIN)


def test_require_checks_role_after_login():
    svc, reg, _, _ = make()
    token, _ = svc.login("1", "ok")
    assert svc.require(token, "staff").user_id == "1"
    expect(lambda: svc.require(token, "customer"), 403, DA.FORBIDDEN)
    expect(lambda: svc.require(None, "staff"), 401, DA.NO_LOGIN)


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
