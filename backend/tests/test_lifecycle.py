"""계정 수명 검사: 알림, 탈퇴, 미가입 정리. LLM을 부르지 않는다. 실제 사용자 파일과 제안 DB는 건드리지 않는다.

실행: venv/bin/python it_web/tests/test_lifecycle.py
"""

import datetime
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
from apps.event_desk.adapters.outbound.repositories import customer_auth as CA  # noqa: E402
from apps.event_desk.adapters.outbound.repositories import proposals_db as P  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="life_test_"))
P.DB_PATH = TMP / "proposals.db"
P.init_db()
A.save_users = lambda: None
client = TestClient(A.app)


def fake_event_request(sess, message, request_id):
    return {"label": "체험", "reply": "x", "extraction": {"장소": "소극장"}, "checks": [], "scores": {}, "session": None}


A.run_event_request = fake_event_request
PW = "life-pass-1"


def staff_headers():
    t = secrets.token_hex(8)
    A.SESSIONS[t] = A.new_session("1")
    return {"X-Session-Token": t}


def make_member(uid="test_life_m"):
    A.USERS[uid] = {"name": "수명 주최사", "org_name": "수명 주최사", "role": "customer", "kind": "member",
                    "customer_id": "C-LIFEM", "status": "approved", "contact_name": "김담당",
                    "contact_phone": "010-1111-2222", "password_hash": CA.hash_password(PW), "assets": {}}
    return uid


def cleanup():
    for uid in list(A.USERS):
        if uid.startswith("test_life"):
            A.USERS.pop(uid, None)
    A.SESSIONS.clear()
    CA._FAILS.clear()


def test_decision_creates_notice_and_read_clears_it():
    make_member()
    client.post("/api/customers/test_life_m/decision", json={"decision": "suspend", "reason": "확인 필요"}, headers=staff_headers())
    tok = client.post("/api/login", json={"user_id": "test_life_m", "password": PW}).json()["token"]
    h = {"X-Session-Token": tok}
    me = client.get("/api/me", headers=h).json()
    assert any("정지" in n["text"] for n in me["notices"]), me["notices"]
    client.post("/api/my/notices/read", headers=h)
    assert client.get("/api/me", headers=h).json()["notices"] == []
    cleanup()


def test_withdraw_needs_password_and_detaches_proposals():
    make_member()
    tok = client.post("/api/login", json={"user_id": "test_life_m", "password": PW}).json()["token"]
    h = {"X-Session-Token": tok}
    pid = client.post("/api/chat", json={"message": "탈퇴 전 제안", "domain": "event"}, headers=h).json()["proposal_id"]
    assert client.post("/api/my/withdraw", json={"password": "wrong-pass-9"}, headers=h).status_code == 401
    assert client.post("/api/my/withdraw", json={"password": PW}, headers=h).status_code == 200
    assert "test_life_m" not in A.USERS
    assert client.get("/api/me", headers=h).status_code == 401
    assert client.post("/api/login", json={"user_id": "test_life_m", "password": PW}).status_code in (401, 404)
    row = P.get_for_user("1", pid)
    assert row is not None and row["owner_customer_id"] == "withdrawn"
    cleanup()


def test_purge_removes_only_idle_guests_and_keeps_their_records():
    old = (datetime.datetime.now() - datetime.timedelta(days=200)).isoformat(timespec="seconds")
    recent = datetime.datetime.now().isoformat(timespec="seconds")
    A.USERS["test_life_old"] = {"name": "test_life_old", "role": "customer", "kind": "guest", "status": "guest",
                                "customer_id": "G-OLD", "password_hash": CA.hash_password(PW), "created_at": old, "assets": {}}
    A.USERS["test_life_new"] = {"name": "test_life_new", "role": "customer", "kind": "guest", "status": "guest",
                                "customer_id": "G-NEW", "password_hash": CA.hash_password(PW), "created_at": recent, "assets": {}}
    pid = P.create("1", "오래된 미가입 제안", {"label": "공연", "reply": "", "extraction": {}, "checks": []}, owner_customer_id="G-OLD")
    with P._connect() as conn:  # 제안도 오래전 활동으로 맞춘다
        conn.execute("UPDATE proposals SET updated_at = ?, created_at = ? WHERE id = ?",
                     (time.time() - 200 * 86400, time.time() - 200 * 86400, pid))
    r = client.post("/api/guests/purge", headers=staff_headers())
    assert r.status_code == 200, r.text
    assert "test_life_old" not in A.USERS and "test_life_new" in A.USERS
    assert client.post("/api/guests/purge", headers={"X-Session-Token": "nope"}).status_code == 401
    rows = P.list_for_user("1")
    assert any(x["message"] == "오래된 미가입 제안" and x["owner_customer_id"] == "withdrawn" for x in rows)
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
