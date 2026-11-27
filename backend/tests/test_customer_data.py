"""손님 제안의 주인과 손님 API 검사. LLM을 부르지 않는다(행사 제안 처리는 가짜 결과로 바꾼다).

실행: venv/bin/python it_web/tests/test_customer_data.py
실제 제안 DB와 사용자 파일은 건드리지 않는다(임시 DB를 쓴다).
"""

import secrets
import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core.app as A
from apps.event_desk.adapters.outbound.repositories import proposals_db as P  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="cust_data_test_"))
P.DB_PATH = TMP / "proposals.db"
P.init_db()
A.save_users = lambda: None  # 사용자 파일에 쓰지 않는다
client = TestClient(A.app)


def fake_event_request(sess, message, request_id):
    """행사 제안 처리를 대신한다. 조건 검사와 점수가 들어 있어야 손님 응답에서 빠지는지 본다."""
    return {"label": "공연", "reply": "대강당은 이미 예약되어 있어 충돌합니다.",
            "extraction": {"장소": "대강당", "일정": "12월 5일", "인원": "150명"},
            "checks": [{"구분": "위반", "내용": "대강당 예약 충돌"}], "scores": {"계획완성도": 2, "운영위험": 2},
            "session": None}


A.run_event_request = fake_event_request

CUST_A = {"login_id": "test_cust_a", "name": "주최사 A", "role": "customer", "customer_id": "C-TESTA",
          "status": "approved", "org_name": "주최사 A", "assets": {}}
CUST_B = {"login_id": "test_cust_b", "name": "주최사 B", "role": "customer", "customer_id": "C-TESTB",
          "status": "approved", "org_name": "주최사 B", "assets": {}}


def setup_users():
    A.USERS[CUST_A["login_id"]] = dict(CUST_A)
    A.USERS[CUST_B["login_id"]] = dict(CUST_B)


def cleanup():
    for uid in ["test_cust_a", "test_cust_b"]:
        A.USERS.pop(uid, None)
    A.SESSIONS.clear()


def token_for(uid: str) -> dict:
    t = secrets.token_hex(8)
    A.SESSIONS[t] = A.new_session(uid)
    return {"X-Session-Token": t}


def test_customer_chat_stores_owner_and_hides_checks():
    setup_users()
    h = token_for("test_cust_a")
    r = client.post("/api/chat", json={"message": "12월 5일 대강당에서 공연", "domain": "event"}, headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    assert "checks" not in body and "scores" not in body, body.keys()
    assert "충돌" not in body["reply"]
    assert body["status"] == "접수됨"
    row = P.get_for_customer("C-TESTA", body["proposal_id"])
    assert row is not None and row["result"]["checks"], "운영자 쪽에는 조건 검사가 그대로 남아야 한다"
    cleanup()


def test_customer_sees_only_own_proposals():
    setup_users()
    ha = token_for("test_cust_a")
    hb = token_for("test_cust_b")
    pa = client.post("/api/chat", json={"message": "A의 제안", "domain": "event"}, headers=ha).json()["proposal_id"]
    pb = client.post("/api/chat", json={"message": "B의 제안", "domain": "event"}, headers=hb).json()["proposal_id"]
    list_a = [p["id"] for p in client.get("/api/my/proposals", headers=ha).json()["proposals"]]
    assert pa in list_a and pb not in list_a
    assert client.get(f"/api/my/proposals/{pb}", headers=ha).status_code == 404  # 존재 여부도 알리지 않는다
    detail = client.get(f"/api/my/proposals/{pa}", headers=ha).json()
    assert "checks" not in detail and "scores" not in detail and "history" not in detail
    assert detail["status"] == "접수됨"
    cleanup()


def test_customer_blocked_from_staff_apis():
    setup_users()
    h = token_for("test_cust_a")
    assert client.get("/api/proposals", headers=h).status_code == 403
    assert client.get("/api/dashboard", headers=h).status_code == 403
    assert client.get("/api/me", headers=h).status_code == 200  # 허용 목록
    cleanup()


def test_staff_still_sees_customer_proposal_with_checks():
    setup_users()
    ha = token_for("test_cust_a")
    pa = client.post("/api/chat", json={"message": "A의 제안", "domain": "event"}, headers=ha).json()["proposal_id"]
    staff = token_for("1")
    r = client.get(f"/api/proposals/{pa}", headers=staff)
    assert r.status_code == 200, r.text
    assert r.json()["result"]["checks"]
    cleanup()


def test_customer_cancel_only_when_received():
    setup_users()
    h = token_for("test_cust_a")
    pid = client.post("/api/chat", json={"message": "취소할 제안", "domain": "event"}, headers=h).json()["proposal_id"]
    assert client.post(f"/api/my/proposals/{pid}/cancel", headers=h).status_code == 200
    assert client.get(f"/api/my/proposals/{pid}", headers=h).status_code == 404
    pid2 = client.post("/api/chat", json={"message": "검토될 제안", "domain": "event"}, headers=h).json()["proposal_id"]
    P.set_status("1", pid2, "검토 중")
    assert client.post(f"/api/my/proposals/{pid2}/cancel", headers=h).status_code == 400
    cleanup()


def test_customer_cannot_use_it_domain():  # IT 문의는 삭제됨: 행사 외 domain은 누구에게나 400
    setup_users()
    h = token_for("test_cust_a")
    r = client.post("/api/chat", json={"message": "와이파이가 안 됩니다", "domain": "it"}, headers=h)
    assert r.status_code == 400, r.status_code
    cleanup()


def test_staff_chat_unchanged_shape():
    staff = token_for("1")
    r = client.post("/api/chat", json={"message": "12월 5일 대강당에서 공연", "domain": "event"}, headers=staff)
    assert r.status_code == 200 and "checks" in r.json()
    cleanup()


def test_staff_list_shows_where_each_proposal_came_from():
    setup_users()
    ha = token_for("test_cust_a")
    pa = client.post("/api/chat", json={"message": "출처 확인용 제안", "domain": "event"}, headers=ha).json()["proposal_id"]
    staff = token_for("1")
    items = client.get("/api/proposals", headers=staff).json()["items"]
    mine = next(i for i in items if i["id"] == pa)
    assert "주최사 A" in mine["source_label"], mine["source_label"]
    ops = [i for i in items if i["id"] != pa and not i.get("owner_customer_id")]
    assert all(i["source_label"] == "운영팀 입력" for i in ops) or not ops
    cleanup()


def test_operator_notice_reaches_customer_but_internal_memo_does_not():
    setup_users()
    ha = token_for("test_cust_a")
    pa = client.post("/api/chat", json={"message": "안내 확인용 제안", "domain": "event"}, headers=ha).json()["proposal_id"]
    staff = token_for("1")
    client.post(f"/api/proposals/{pa}/notes", json={"text": "내부 검토 메모입니다", "to_customer": False}, headers=staff)
    client.post(f"/api/proposals/{pa}/notes", json={"text": "대강당 일정이 겹쳐 반려합니다", "to_customer": True}, headers=staff)
    detail = client.get(f"/api/my/proposals/{pa}", headers=ha).json()
    texts = [n["text"] for n in detail["notices"]]
    assert texts == ["대강당 일정이 겹쳐 반려합니다"], texts
    assert "내부 검토 메모" not in str(detail)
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
