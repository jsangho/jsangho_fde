"""달력과 검토 대기열의 HTTP 검사: 인증, 사용자 분리, 제외 상태, 기본값, 정렬, 대시보드와의 일치. 파일 쓰기는 막는다.

실행: venv/bin/python it_web/tests/test_schedule_http.py
"""

import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core.app as A
from apps.event_desk.adapters.outbound.repositories import customer_auth as CA  # noqa: E402
from apps.event_desk.adapters.outbound.repositories import proposals_db as P  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

P.DB_PATH = Path(tempfile.mkdtemp(prefix="sched_http_")) / "p.db"
P.init_db()
A.save_users = lambda: None
A._save_sessions = lambda: None
A.SESSIONS_FILE = Path(tempfile.mkdtemp()) / "sessions.json"  # 실제 세션 파일을 건드리지 않는다
A._save_events = lambda: None
PLANS = {
    "V": ({"장소": "대강당", "일정": "12월 5일"}, [{"구분": "위반", "항목": "장소", "내용": "겹침"}]),
    "S": ({"장소": "없는장소", "일정": "12월 3일"}, [{"구분": "부족", "항목": "장비", "내용": "부족"}]),
    "R": ({"장소": "없는장소", "일정": "12월 3일"}, [{"구분": "위반", "항목": "x", "내용": "y"}]),
}


def fake_run(sess, message, request_id):
    key = next(k for k in PLANS if f"[{k}]" in message)
    ext, checks = PLANS[key]
    return {"label": "" if key == "S" else "공연", "reply": "x", "extraction": dict(ext), "checks": checks, "scores": {}}


A.run_event_request = fake_run
A.USERS["1"]["password_hash"] = CA.hash_password("sched-http-1")
A.USERS["2"]["password_hash"] = CA.hash_password("sched-http-2")
client = TestClient(A.app)


def login(uid, pw):
    return {"X-Session-Token": client.post("/api/login", json={"user_id": uid, "password": pw}).json()["token"]}


def test_queue_and_calendar_over_http():
    h1 = login("1", "sched-http-1")
    ids = {k: client.post("/api/chat", json={"message": f"[{k}] 문의" + "x" * 90, "domain": "event"}, headers=h1).json()["proposal_id"] for k in PLANS}
    rejected = ids["R"]
    client.post(f"/api/proposals/{rejected}/status", json={"status": "반려"}, headers=h1)
    q = client.get("/api/queue", headers=h1).json()["items"]
    assert [i["id"] for i in q] == [ids["V"], ids["S"]]  # 위반이 부족보다 먼저, 반려는 빠짐
    s_item = next(i for i in q if i["id"] == ids["S"])
    assert s_item["label"] == "빈값" and len(s_item["message"]) == 80
    dash = client.get("/api/dashboard", headers=h1).json()
    assert dash["needs_check"] == len(q)  # 대시보드 확인 필요 건수 = 대기열 길이
    cal = client.get("/api/calendar", headers=h1).json()
    assert {"items", "venues", "equipment", "bookings", "equipment_bookings"} <= set(cal)
    assert all(set(i) >= {"id", "message", "label", "status", "assignee", "venue", "schedule_text", "date", "equipment"} for i in cal["items"])


def test_other_user_sees_empty_queue_and_calendar_and_401_without_token():
    h2 = login("2", "sched-http-2")
    assert client.get("/api/queue", headers=h2).json()["items"] == []
    assert client.get("/api/calendar", headers=h2).json()["items"] == []
    assert client.get("/api/queue").status_code == 401
    assert client.get("/api/calendar", headers={"X-Session-Token": "bad"}).status_code == 401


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
