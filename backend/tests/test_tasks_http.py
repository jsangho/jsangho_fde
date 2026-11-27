"""할 일 라우트의 HTTP 검사: 추가, 수정, 삭제, 담당자 중복 409, 다른 사용자 404, 401. 파일 쓰기는 막는다.

실행: venv/bin/python it_web/tests/test_tasks_http.py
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

P.DB_PATH = Path(tempfile.mkdtemp(prefix="tasks_http_")) / "p.db"
P.init_db()
A.save_users = lambda: None
A._save_sessions = lambda: None
A.SESSIONS_FILE = Path(tempfile.mkdtemp()) / "sessions.json"  # 실제 세션 파일을 건드리지 않는다
A._save_events = lambda: None
A.run_event_request = lambda sess, message, request_id: {
    "label": "공연", "reply": "x", "extraction": {"장소": "야외 광장", "일정": "12월 9일" if "다른" in message else "12월 1일"},
    "checks": [], "scores": {}}
A.USERS["1"]["password_hash"] = CA.hash_password("tasks-http-1")
A.USERS["2"]["password_hash"] = CA.hash_password("tasks-http-2")
client = TestClient(A.app)


def login(uid, pw):
    return {"X-Session-Token": client.post("/api/login", json={"user_id": uid, "password": pw}).json()["token"]}


def test_checklist_add_update_delete_over_http():
    h = login("1", "tasks-http-1")
    pid = client.post("/api/chat", json={"message": "문의", "domain": "event"}, headers=h).json()["proposal_id"]
    client.post(f"/api/proposals/{pid}/status", json={"status": "확정"}, headers=h)
    base = client.get(f"/api/proposals/{pid}/checklist", headers=h).json()["items"]
    assert len(base) == 6  # 기본 항목
    r = client.post(f"/api/proposals/{pid}/checklist", json={"text": "  추가  ", "owner": " 김 ", "due": "2026-11-30"}, headers=h)
    assert r.status_code == 200 and r.json()["items"][-1]["text"] == "추가" and r.json()["items"][-1]["owner"] == "김"
    r = client.post(f"/api/proposals/{pid}/checklist", json={"text": " "}, headers=h)
    assert r.status_code == 400 and r.json() == {"detail": "할 일 내용을 입력해 주세요."}
    r = client.post("/api/proposals/99999/checklist", json={"text": "x"}, headers=h)
    assert r.status_code == 404 and r.json() == {"detail": "제안을 찾을 수 없습니다."}
    item_id = r.status_code and client.get(f"/api/proposals/{pid}/checklist", headers=h).json()["items"][-1]["id"]
    r = client.put(f"/api/checklist/{item_id}", json={"done": True}, headers=h)
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert client.get(f"/api/proposals/{pid}/checklist", headers=h).json()["items"][-1]["done"] is True
    assert client.put("/api/checklist/99999", json={"done": True}, headers=h).json() == {"detail": "할 일을 찾을 수 없습니다."}
    assert client.delete(f"/api/checklist/{item_id}", headers=h).json() == {"ok": True}
    assert client.delete(f"/api/checklist/{item_id}", headers=h).status_code == 404


def test_staff_duplicate_409_and_tasks_list():
    h = login("1", "tasks-http-1")
    assert client.post("/api/staff", json={"name": "박담당"}, headers=h).status_code == 200
    r = client.post("/api/staff", json={"name": "박담당"}, headers=h)
    assert r.status_code == 409 and r.json() == {"detail": "같은 이름의 담당자가 이미 있습니다."}
    assert client.post("/api/staff", json={"name": " "}, headers=h).status_code == 400
    listed = client.get("/api/tasks", headers=h).json()
    assert "items" in listed and any(s["name"] == "박담당" for s in listed["staff"])
    sid = next(s["id"] for s in listed["staff"] if s["name"] == "박담당")
    assert client.delete(f"/api/staff/{sid}", headers=h).status_code == 200
    assert client.delete(f"/api/staff/{sid}", headers=h).json() == {"detail": "담당자를 찾을 수 없습니다."}


def test_other_user_cannot_touch_my_checklist_item():
    h1 = login("1", "tasks-http-1")
    pid = client.post("/api/chat", json={"message": "다른 사람 문의", "domain": "event"}, headers=h1).json()["proposal_id"]
    client.post(f"/api/proposals/{pid}/status", json={"status": "확정"}, headers=h1)
    item_id = client.get(f"/api/proposals/{pid}/checklist", headers=h1).json()["items"][0]["id"]
    h2 = login("2", "tasks-http-2")
    assert client.put(f"/api/checklist/{item_id}", json={"done": True}, headers=h2).status_code == 404
    assert client.delete(f"/api/checklist/{item_id}", headers=h2).status_code == 404
    assert client.get("/api/tasks").status_code == 401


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
