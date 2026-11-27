"""역할(손님, 운영자, 개발자) 기본 검사. LLM을 부르지 않는다.

실행: venv/bin/python it_web/tests/test_roles.py
"""

import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core.app as A
from fastapi import HTTPException  # noqa: E402


def test_existing_accounts_are_staff():
    assert A.user_role("1") == "staff"
    assert A.user_role("2") == "staff"


def test_missing_or_unknown_role_falls_back_to_staff():
    original = A.USERS.get("1", {}).get("role")
    A.USERS["1"]["role"] = "사장님"  # 잘못된 값
    try:
        assert A.user_role("1") == "staff"
    finally:
        A.USERS["1"]["role"] = original
    A.USERS["1"].pop("role", None)
    try:
        assert A.user_role("1") == "staff"
    finally:
        A.USERS["1"]["role"] = original


def test_session_view_carries_role():
    sess = A.Session(user_id="1")
    assert A.session_view(sess)["role"] == "staff"


def test_require_role_allows_and_refuses():  # 역할 확인은 인증 서비스가 맡는다(토큰 기준)
    from apps.event_desk.app.use_cases.interactor.auth import AuthError
    A.SESSIONS["rr-staff"] = A.new_session("1")  # 운영자
    try:
        assert A.AUTH.require("rr-staff", "staff").user_id == "1"  # 통과해야 함
        assert A.AUTH.require("rr-staff", "staff", "dev").user_id == "1"
        try:
            A.AUTH.require("rr-staff", "customer")
        except AuthError as e:
            assert e.status == 403
        else:
            raise AssertionError("운영자가 손님 전용 기능에 들어갔다")
    finally:
        A.SESSIONS.pop("rr-staff", None)


def test_staff_session_has_no_customer_id():
    sess = A.new_session("1")
    assert sess.customer_id is None and sess.user_id == "1"
    assert A.session_view(sess)["customer_id"] is None


def _with_customer(uid="cust_test"):
    A.USERS[uid] = {"name": "테스트 주최사", "role": "customer", "customer_id": "C-TEST", "assets": {}}
    return uid


def test_customer_session_carries_customer_id():
    uid = _with_customer()
    try:
        sess = A.new_session(uid)
        assert sess.customer_id == "C-TEST"
        assert A.user_role(uid) == "customer"
    finally:
        A.USERS.pop(uid, None)


def test_auth_checks_login_then_role():
    uid = _with_customer()
    token = "test-token-stage2"
    A.SESSIONS[token] = A.new_session(uid)
    staff_token = "test-token-staff"
    A.SESSIONS[staff_token] = A.new_session("1")
    from apps.event_desk.app.use_cases.interactor.auth import AuthError
    try:
        try:
            A.auth(None, "customer")
        except AuthError as e:
            assert e.status == 401
        else:
            raise AssertionError("로그인 없이 통과했다")
        try:
            A.auth(staff_token, "customer")
        except AuthError as e:
            assert e.status == 403
        else:
            raise AssertionError("운영자가 손님 기능에 통과했다")
        assert A.auth(token, "customer").customer_id == "C-TEST"
        assert A.auth(staff_token).user_id == "1"
    finally:
        A.SESSIONS.pop(token, None)
        A.SESSIONS.pop(staff_token, None)
        A.USERS.pop(uid, None)


def main() -> int:
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for t in tests:
        try:
            t()
            print("통과", t.__name__)
        except Exception:
            failed += 1
            print("실패", t.__name__)
            traceback.print_exc()
    print("모두 통과" if not failed else f"{failed}건 실패")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
