"""미가입 제안 검사: 가입 없이 낸 제안이 같은 ID와 비밀번호로 다시 보이는지. LLM을 부르지 않는다.

실행: venv/bin/python it_web/tests/test_guest.py
실제 사용자 파일과 제안 DB는 건드리지 않는다(임시 DB, 저장 막음).
"""

import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core.app as A
A.SESSIONS_FILE = Path(tempfile.mkdtemp()) / "sessions.json"  # 실제 세션 파일을 건드리지 않는다
from apps.event_desk.adapters.outbound.repositories import customer_auth as CA  # noqa: E402
from apps.event_desk.adapters.outbound.repositories import proposals_db as P  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="guest_test_"))
P.DB_PATH = TMP / "proposals.db"
P.init_db()
A.save_users = lambda: None
client = TestClient(A.app)


def fake_event_request(sess, message, request_id):
    return {"label": "공연", "reply": "충돌 있음",
            "extraction": {"장소": "대강당", "일정": "12월 5일"},
            "checks": [{"구분": "위반"}], "scores": {"계획완성도": 2}, "session": None}


A.run_event_request = fake_event_request

GID = "test_guest_1"
PW = "guest-pass-1"
FORM = {"login_id": GID, "password": PW, "message": "12월 5일 소극장 공연을 열고 싶습니다."}


def cleanup():
    for uid in list(A.USERS):
        if uid.startswith("test_guest") or uid.startswith("test_member"):
            A.USERS.pop(uid, None)
    CA._FAILS.clear()
    A.SESSIONS.clear()
    A.HITS.clear()  # 테스트 클라이언트는 모두 같은 주소라 시간당 제한을 테스트마다 비운다


def test_guest_submit_creates_account_and_proposal():
    cleanup()
    r = client.post("/api/guest/proposal", json=FORM)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["proposal_id"] and "checks" not in body
    assert A.USERS[GID]["kind"] == "guest" and A.USERS[GID]["status"] == "guest"
    assert "guest-pass-1" not in str(A.USERS[GID])
    for field in ["org_name", "contact_name", "contact_phone"]:
        assert field not in A.USERS[GID], field  # 미가입은 주최사와 연락처를 저장하지 않는다
    cleanup()


def test_same_id_and_password_sees_the_proposals():
    cleanup()
    client.post("/api/guest/proposal", json=FORM)
    login = client.post("/api/login", json={"user_id": GID, "password": PW})
    assert login.status_code == 200, login.text
    body = login.json()
    assert body["role"] == "customer" and body["kind"] == "guest" and body["approval"] == "guest"
    h = {"X-Session-Token": body["token"]}
    rows = client.get("/api/my/proposals", headers=h).json()["proposals"]
    assert len(rows) == 1 and rows[0]["status"] == "접수됨"
    cleanup()


def test_second_submit_needs_same_password_and_adds_to_account():
    cleanup()
    client.post("/api/guest/proposal", json=FORM)
    wrong = client.post("/api/guest/proposal", json={**FORM, "password": "not-the-one"})
    assert wrong.status_code == 401
    ok = client.post("/api/guest/proposal", json={**FORM, "message": "두 번째 제안입니다."})
    assert ok.status_code == 200, ok.text
    token = client.post("/api/login", json={"user_id": GID, "password": PW}).json()["token"]
    rows = client.get("/api/my/proposals", headers={"X-Session-Token": token}).json()["proposals"]
    assert len(rows) == 2
    cleanup()


def test_member_id_cannot_be_used_for_guest_submit():
    cleanup()
    A.USERS["test_member_x"] = {"name": "가입자", "role": "customer", "customer_id": "C-MEM",
                                "status": "approved", "password_hash": CA.hash_password("member-pass-1"), "assets": {}}
    r = client.post("/api/guest/proposal", json={**FORM, "login_id": "test_member_x", "password": "member-pass-1"})
    assert r.status_code == 409
    cleanup()


def test_guest_form_validation():
    cleanup()
    assert client.post("/api/guest/proposal", json={**FORM, "password": "short"}).status_code == 400
    assert client.post("/api/guest/proposal", json={**FORM, "login_id": "x y"}).status_code == 400
    assert client.post("/api/guest/proposal", json={**FORM, "message": "   "}).status_code == 400
    cleanup()


def test_guest_limited_to_event_domain():
    cleanup()
    client.post("/api/guest/proposal", json=FORM)
    token = client.post("/api/login", json={"user_id": GID, "password": PW}).json()["token"]
    r = client.post("/api/chat", json={"message": "와이파이", "domain": "it"}, headers={"X-Session-Token": token})
    assert r.status_code == 400  # IT 문의는 삭제됨
    cleanup()


def test_guest_proposal_count_limit():
    cleanup()
    for _ in range(CA.GUEST_MAX_PROPOSALS):
        assert client.post("/api/guest/proposal", json=FORM).status_code == 200
    r = client.post("/api/guest/proposal", json=FORM)
    assert r.status_code == 429, r.status_code
    cleanup()


def test_guest_chat_proposals_obey_the_same_count_limit():
    cleanup()
    client.post("/api/guest/proposal", json=FORM)
    token = client.post("/api/login", json={"user_id": GID, "password": PW}).json()["token"]
    codes = [client.post("/api/chat", json={"message": f"12월 5일 소극장 공연 {i}", "domain": "event"},
                         headers={"X-Session-Token": token}).status_code for i in range(CA.GUEST_MAX_PROPOSALS + 3)]
    stored = len(P.list_for_customer(A.USERS[GID]["customer_id"]))
    assert stored == CA.GUEST_MAX_PROPOSALS, stored  # 채팅으로 우회해도 계정당 제안 수는 넘지 않는다
    assert codes[-1] == 429 and codes[:CA.GUEST_MAX_PROPOSALS - 1] == [200] * (CA.GUEST_MAX_PROPOSALS - 1), codes
    cleanup()


def test_guest_cannot_reach_staff_apis():
    cleanup()
    client.post("/api/guest/proposal", json=FORM)
    token = client.post("/api/login", json={"user_id": GID, "password": PW}).json()["token"]
    h = {"X-Session-Token": token}
    assert client.get("/api/proposals", headers=h).status_code == 403
    assert client.get("/api/dashboard", headers=h).status_code == 403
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
