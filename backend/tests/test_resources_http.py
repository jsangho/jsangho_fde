"""자원 라우트의 HTTP 검사: 상태 코드와 응답 본문, 그리고 쓰기가 실제 자원 기록에 들어가는지. 파일 쓰기는 막는다.

실행: venv/bin/python it_web/tests/test_resources_http.py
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

P.DB_PATH = Path(tempfile.mkdtemp(prefix="res_http_")) / "p.db"
P.init_db()
A.save_users = lambda: None
A._save_sessions = lambda: None
A.SESSIONS_FILE = Path(tempfile.mkdtemp()) / "sessions.json"  # 실제 세션 파일을 건드리지 않는다
SAVES = []
A._save_events = lambda: SAVES.append(1)
A.USERS["1"]["password_hash"] = CA.hash_password("res-http-1")
client = TestClient(A.app)


def headers():
    return {"X-Session-Token": client.post("/api/login", json={"user_id": "1", "password": "res-http-1"}).json()["token"]}


def test_add_conflict_and_error_body():
    h = headers()
    r = client.post("/api/resources/venues", json={"name": "테스트홀", "capacity": 40}, headers=h)
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert "테스트홀" in A.EVENTS["1"]["venues"] and SAVES
    r = client.post("/api/resources/venues", json={"name": "테스트홀", "capacity": 40}, headers=h)
    assert r.status_code == 409 and r.json() == {"detail": "이미 있는 장소 이름입니다."}
    r = client.post("/api/resources/equipment", json={"name": "테스트마이크", "total": 1, "available": 2}, headers=h)
    assert r.status_code == 400 and r.json() == {"detail": "사용 가능 수량은 보유 수량을 넘을 수 없습니다."}


def test_update_missing_is_404_and_update_writes_through():
    h = headers()
    r = client.put("/api/resources/venues/없는곳", json={"capacity": 3}, headers=h)
    assert r.status_code == 404 and r.json() == {"detail": "장소를 찾을 수 없습니다."}
    r = client.put("/api/resources/venues/테스트홀", json={"capacity": 55, "booked_dates": ["2026-12-09"], "day_price": 77}, headers=h)
    assert r.status_code == 200
    rec = A.EVENTS["1"]["venues"]["테스트홀"]
    assert rec["capacity"] == 55 and rec["booked_dates"] == ["2026-12-09"] and rec["day_price"] == 77
    r = client.put("/api/resources/equipment/없는장비", json={"total": 1, "available": 1}, headers=h)
    assert r.status_code == 404 and r.json() == {"detail": "장비를 찾을 수 없습니다."}


def test_anonymous_is_401():
    assert client.get("/api/resources").status_code == 401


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
