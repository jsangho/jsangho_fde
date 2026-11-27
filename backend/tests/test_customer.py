"""손님 가입, 승인, 로그인 검사. LLM을 부르지 않고, 실제 users_db.json에는 쓰지 않는다.

실행: venv/bin/python it_web/tests/test_customer.py
"""

import secrets
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import tempfile
from pathlib import Path
import core.app as A
A.SESSIONS_FILE = Path(tempfile.mkdtemp()) / "sessions.json"  # 실제 세션 파일을 건드리지 않는다
from apps.event_desk.adapters.outbound.repositories import customer_auth as CA  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

# 실제 파일에 쓰지 않도록 저장을 막는다.
A.save_users = lambda: None
client = TestClient(A.app)

GOOD = {"login_id": "test_org_1", "password": "correct-horse-1", "org_name": "테스트 주최사",
        "contact_name": "김담당", "contact_phone": "010-1234-5678"}


def cleanup():
    for uid in [k for k in list(A.USERS) if k.startswith("test_")]:
        A.USERS.pop(uid, None)
    CA._FAILS.clear()


def staff_headers():
    token = secrets.token_hex(8)
    A.SESSIONS[token] = A.new_session("1")
    return {"X-Session-Token": token}


def test_password_hash_roundtrip():
    h = CA.hash_password("abcdefgh")
    assert "abcdefgh" not in h
    assert CA.verify_password("abcdefgh", h)
    assert not CA.verify_password("abcdefgX", h)


def test_signup_creates_pending_customer_without_plain_password():
    cleanup()
    r = client.post("/api/customer/signup", json=GOOD)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "pending"
    rec = A.USERS["test_org_1"]
    assert rec["role"] == "customer" and rec["status"] == "pending"
    assert rec["customer_id"].startswith("C-")
    assert "correct-horse-1" not in str(rec)
    cleanup()


def test_signup_validation():
    cleanup()
    assert client.post("/api/customer/signup", json={**GOOD, "password": "short"}).status_code == 400
    assert client.post("/api/customer/signup", json={**GOOD, "contact_phone": "12345"}).status_code == 400
    assert client.post("/api/customer/signup", json={**GOOD, "login_id": "1"}).status_code == 400  # 기존 계정과 겹침
    assert client.post("/api/customer/signup", json=GOOD).status_code == 200
    assert client.post("/api/customer/signup", json=GOOD).status_code == 400  # 중복
    cleanup()


def test_customer_login_needs_correct_password():
    cleanup()
    client.post("/api/customer/signup", json=GOOD)
    assert client.post("/api/login", json={"user_id": "test_org_1"}).status_code == 401
    assert client.post("/api/login", json={"user_id": "test_org_1", "password": "wrong-password"}).status_code == 401
    ok = client.post("/api/login", json={"user_id": "test_org_1", "password": GOOD["password"]})
    assert ok.status_code == 200
    body = ok.json()
    assert body["role"] == "customer" and body["approval"] == "pending"
    assert "password_hash" not in str(body) and "pbkdf2" not in str(body)
    cleanup()


def test_pending_customer_cannot_submit_until_approved():
    cleanup()
    client.post("/api/customer/signup", json=GOOD)
    token = client.post("/api/login", json={"user_id": "test_org_1", "password": GOOD["password"]}).json()["token"]
    H = {"X-Session-Token": token}
    r = client.post("/api/chat", json={"message": "12월 5일 대강당 공연", "domain": "event"}, headers=H)
    assert r.status_code == 403, r.status_code
    sh = staff_headers()
    assert client.post("/api/customers/test_org_1/decision", json={"decision": "approve"}, headers=sh).status_code == 200
    assert A.USERS["test_org_1"]["status"] == "approved"
    from apps.event_desk.domain.entities import submission as D
    assert D.submit_block_reason(A.USERS["test_org_1"]["status"]) is None  # 승인 후에는 통과
    cleanup()


def test_only_staff_can_list_and_decide():
    cleanup()
    client.post("/api/customer/signup", json=GOOD)
    token = client.post("/api/login", json={"user_id": "test_org_1", "password": GOOD["password"]}).json()["token"]
    assert client.get("/api/customers/pending", headers={"X-Session-Token": token}).status_code == 403
    assert client.post("/api/customers/test_org_1/decision", json={"decision": "approve"},
                       headers={"X-Session-Token": token}).status_code == 403
    rows = client.get("/api/customers/pending", headers=staff_headers()).json()["pending"]
    assert any(r["login_id"] == "test_org_1" and r["contact_phone"] == GOOD["contact_phone"] for r in rows)
    assert "password_hash" not in str(rows)
    cleanup()


def test_lockout_after_repeated_failures():
    cleanup()
    client.post("/api/customer/signup", json=GOOD)
    for _ in range(CA.MAX_FAILS):
        client.post("/api/login", json={"user_id": "test_org_1", "password": "nope-nope"})
    r = client.post("/api/login", json={"user_id": "test_org_1", "password": GOOD["password"]})
    assert r.status_code == 429, r.status_code
    cleanup()


def test_staff_login_needs_password():
    saved = A.USERS["1"].get("password_hash")
    A.USERS["1"]["password_hash"] = CA.hash_password("staff-test-pw")
    try:
        assert client.post("/api/login", json={"user_id": "1"}).status_code == 401
        assert client.post("/api/login", json={"user_id": "1", "password": "wrong-pw-here"}).status_code == 401
        r = client.post("/api/login", json={"user_id": "1", "password": "staff-test-pw"})
        assert r.status_code == 200 and r.json()["role"] == "staff"
    finally:
        if saved is None:
            A.USERS["1"].pop("password_hash", None)
        else:
            A.USERS["1"]["password_hash"] = saved


def test_staff_without_password_is_refused():
    saved = A.USERS["2"].get("password_hash")
    A.USERS["2"].pop("password_hash", None)
    try:
        assert client.post("/api/login", json={"user_id": "2", "password": "anything-x"}).status_code == 409
    finally:
        if saved is not None:
            A.USERS["2"]["password_hash"] = saved


def test_reject_reason_suspend_resume_and_profile():
    cleanup()
    client.post("/api/customer/signup", json=GOOD)
    sh = staff_headers()
    assert client.post("/api/customers/test_org_1/decision", json={"decision": "reject"}, headers=sh).status_code == 400
    assert client.post("/api/customers/test_org_1/decision", json={"decision": "reject", "reason": "정보 불일치"}, headers=sh).status_code == 200
    body = client.post("/api/login", json={"user_id": "test_org_1", "password": GOOD["password"]}).json()
    assert body["approval"] == "rejected" and body["decision_reason"] == "정보 불일치"
    h = {"X-Session-Token": body["token"]}
    assert client.post("/api/chat", json={"message": "제안", "domain": "event"}, headers=h).status_code == 403
    assert client.post("/api/customers/test_org_1/decision", json={"decision": "resume"}, headers=sh).status_code == 200
    assert client.post("/api/customers/test_org_1/decision", json={"decision": "suspend", "reason": "확인 필요"}, headers=sh).status_code == 200
    body2 = client.post("/api/login", json={"user_id": "test_org_1", "password": GOOD["password"]}).json()
    assert body2["approval"] == "suspended"
    h2 = {"X-Session-Token": body2["token"]}
    assert client.post("/api/chat", json={"message": "제안", "domain": "event"}, headers=h2).status_code == 403
    assert client.post("/api/my/profile", json={"org_name": "새 주최사", "contact_name": "이담당", "contact_phone": "010-9999-8888"}, headers=h2).status_code == 200
    assert A.USERS["test_org_1"]["contact_phone"] == "010-9999-8888"
    assert client.post("/api/my/profile", json={"org_name": "x", "contact_name": "y", "contact_phone": "123"}, headers=h2).status_code == 400
    cleanup()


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
    cleanup()
    print("모두 통과" if not failed else f"{failed}건 실패")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
