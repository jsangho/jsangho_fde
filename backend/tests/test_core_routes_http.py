"""고객 관리, 보고서, 분석, 대화 초기화의 HTTP 검사: 상태 코드와 응답 본문, 사용자 분리, 401. 파일 쓰기는 막는다.

실행: venv/bin/python it_web/tests/test_core_routes_http.py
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

P.DB_PATH = Path(tempfile.mkdtemp(prefix="core_http_")) / "p.db"
P.init_db()
A.save_users = lambda: None
A._save_sessions = lambda: None
A.SESSIONS_FILE = Path(tempfile.mkdtemp()) / "sessions.json"  # 실제 세션 파일을 건드리지 않는다
A._save_events = lambda: None
A.run_event_request = lambda sess, message, request_id: {
    "label": "공연", "reply": "x", "extraction": {"장소": "야외 광장", "일정": "12월 1일"}, "checks": [], "scores": {}}
A.USERS["1"]["password_hash"] = CA.hash_password("core-http-1")
A.USERS["2"]["password_hash"] = CA.hash_password("core-http-2")
client = TestClient(A.app)


def login(uid, pw):
    return {"X-Session-Token": client.post("/api/login", json={"user_id": uid, "password": pw}).json()["token"]}


def test_customers_create_update_and_errors_over_http():
    h = login("1", "core-http-1")
    r = client.post("/api/customers", json={"name": "가나", "contact": "010-1"}, headers=h)
    assert r.status_code == 200 and r.json()["name"] == "가나"
    cid = r.json()["id"]
    assert client.post("/api/customers", json={"name": "가나"}, headers=h).json() == {"detail": "같은 이름의 고객이 이미 있습니다."}
    assert client.post("/api/customers", json={"name": " "}, headers=h).status_code == 400
    r = client.put(f"/api/customers/{cid}", json={"name": "가나2"}, headers=h)
    assert r.status_code == 200 and r.json()["name"] == "가나2"
    assert client.put("/api/customers/99999", json={"name": "x"}, headers=h).json() == {"detail": "고객을 찾을 수 없습니다."}
    other = login("2", "core-http-2")
    assert client.get(f"/api/customers/{cid}", headers=other).status_code == 404  # 다른 사용자 고객은 보이지 않는다
    assert client.get("/api/customers").status_code == 401


def test_report_analysis_and_reset_over_http():
    h = login("1", "core-http-1")
    client.post("/api/chat", json={"message": "공연 문의", "domain": "event"}, headers=h)
    assert client.get("/api/analysis", headers=h).json()["label"] == "공연"
    rep = client.get("/api/report.xlsx", headers=h)
    assert rep.status_code == 200 and rep.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert rep.headers["content-disposition"] == 'attachment; filename="report.xlsx"'
    reset = client.post("/api/reset", headers=h)
    assert reset.status_code == 200 and reset.json()["user_id"] == "1"
    assert client.get("/api/analysis", headers=h).json()["label"] == "공연"  # 초기화는 마지막 분석 결과를 지우지 않는다(기존 동작)
    assert client.get("/api/report.xlsx").status_code == 401
    assert client.post("/api/reset").status_code == 401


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
