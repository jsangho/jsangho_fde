"""남은 기능 검사: 손님 파일 업로드, 비밀번호 변경과 재설정, 세션 만료, 미가입 IP 제한. LLM을 부르지 않는다.

실행: venv/bin/python it_web/tests/test_remaining.py
실제 사용자 파일과 제안 DB는 건드리지 않는다.
"""

import secrets
import sys
import tempfile
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core.app as A
A.SESSIONS_FILE = Path(tempfile.mkdtemp()) / "sessions.json"  # 실제 세션 파일을 건드리지 않는다
from apps.event_desk.domain.entities import submission as D  # noqa: E402
from apps.event_desk.adapters.outbound.repositories import customer_auth as CA  # noqa: E402
from apps.event_desk.adapters.outbound.repositories import proposals_db as P  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="remaining_test_"))
P.DB_PATH = TMP / "proposals.db"
P.init_db()
A.save_users = lambda: None
client = TestClient(A.app)


def fake_event_request(sess, message, request_id):
    return {"label": "체험", "reply": "충돌 있음", "extraction": {"장소": "소극장"},
            "checks": [{"구분": "위반"}], "scores": {"계획완성도": 1}, "session": None}


A.run_event_request = fake_event_request

OLD_PW = "first-pass-1"
NEW_PW = "second-pass-2"


def make_customer(uid="test_rem_c", pw=OLD_PW):
    A.USERS[uid] = {"name": "남은기능 주최사", "role": "customer", "customer_id": "C-REM",
                    "kind": "member", "org_name": "남은기능 주최사", "status": "approved",
                    "password_hash": CA.hash_password(pw), "assets": {}}
    return uid


def login(uid, pw):
    return client.post("/api/login", json={"user_id": uid, "password": pw})


def cleanup():
    for uid in list(A.USERS):
        if uid.startswith("test_rem"):
            A.USERS.pop(uid, None)
    A.SESSIONS.clear()
    A.HITS.clear()
    CA._FAILS.clear()


def test_customer_uploads_a_file():
    make_customer()
    tok = login("test_rem_c", OLD_PW).json()["token"]
    r = client.post("/api/proposals/upload", content="12월 5일 소극장 체험 제안입니다.".encode("utf-8"),
                    headers={"X-Session-Token": tok, "X-Filename": "proposal.txt", "Content-Type": "application/octet-stream"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert "checks" not in body and body["status"] == "접수됨"
    cleanup()


def test_password_change_checks_old_and_logs_out_other_sessions():
    make_customer()
    t1 = login("test_rem_c", OLD_PW).json()["token"]
    t2 = login("test_rem_c", OLD_PW).json()["token"]
    h1 = {"X-Session-Token": t1}
    bad = client.post("/api/my/password", json={"old_password": "wrong-old-1", "new_password": NEW_PW}, headers=h1)
    assert bad.status_code == 401
    short = client.post("/api/my/password", json={"old_password": OLD_PW, "new_password": "short"}, headers=h1)
    assert short.status_code == 400
    ok = client.post("/api/my/password", json={"old_password": OLD_PW, "new_password": NEW_PW}, headers=h1)
    assert ok.status_code == 200, ok.text
    assert client.get("/api/me", headers={"X-Session-Token": t2}).status_code == 401  # 다른 기기는 끊긴다
    assert client.get("/api/me", headers=h1).status_code == 200  # 지금 기기는 그대로
    assert login("test_rem_c", OLD_PW).status_code == 401
    assert login("test_rem_c", NEW_PW).status_code == 200
    cleanup()


def test_staff_can_reset_customer_password_and_customer_cannot():
    make_customer()
    ht = {"X-Session-Token": login("test_rem_c", OLD_PW).json()["token"]}
    assert client.post("/api/customers/test_rem_c/reset-password",
                       json={"old_password": "", "new_password": NEW_PW}, headers=ht).status_code == 403
    staff = secrets.token_hex(8)
    A.SESSIONS[staff] = A.new_session("1")
    r = client.post("/api/customers/test_rem_c/reset-password",
                    json={"old_password": "", "new_password": NEW_PW}, headers={"X-Session-Token": staff})
    assert r.status_code == 200, r.text
    assert login("test_rem_c", NEW_PW).status_code == 200
    cleanup()


def test_idle_session_expires():
    make_customer()
    tok = login("test_rem_c", OLD_PW).json()["token"]
    A.SESSIONS[tok].last_seen = time.time() - A.SESSION_IDLE_SECONDS - 60
    r = client.get("/api/me", headers={"X-Session-Token": tok})
    assert r.status_code == 401, r.status_code
    assert tok not in A.SESSIONS
    cleanup()


def test_guest_submissions_limited_per_address():
    A.HITS.clear()
    statuses = []
    for i in range(D.GUEST_IP_MAX + 1):
        r = client.post("/api/guest/proposal", json={"login_id": f"test_rem_g{i}", "password": "guest-pass-1",
                                                     "message": "제안 내용입니다."})
        statuses.append(r.status_code)
    assert statuses[-1] == 429 and statuses[:-1].count(200) == D.GUEST_IP_MAX, statuses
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
