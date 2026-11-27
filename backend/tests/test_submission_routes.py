"""제출 라우트의 HTTP 검사: 실제 저장소 어댑터와 앱을 쓰되 파일 저장과 LLM은 막는다.

실행: venv/bin/python it_web/tests/test_submission_routes.py
실제 사용자 파일과 제안 DB는 건드리지 않는다(임시 DB, 저장 막음, 가짜 분석기).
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

P.DB_PATH = Path(tempfile.mkdtemp(prefix="sub_routes_")) / "proposals.db"
P.init_db()
A.save_users = lambda: None
A.run_event_request = lambda sess, message, request_id: {
    "label": "공연", "reply": "충돌 있음", "extraction": {"장소": "대강당"}, "checks": [], "scores": {}}
client = TestClient(A.app)
PW = "route-pass-1"


def cleanup():
    for uid in list(A.USERS):
        if uid.startswith("rt_"):
            A.USERS.pop(uid, None)
    CA._FAILS.clear()
    A.SESSIONS.clear()
    A.HITS.clear()


def guest_token(login_id: str) -> dict:
    client.post("/api/guest/proposal", json={"login_id": login_id, "password": PW, "message": "첫 제안입니다."})
    tok = client.post("/api/login", json={"user_id": login_id, "password": PW}).json()["token"]
    return {"X-Session-Token": tok}


def test_upload_empty_body_is_400_and_stores_nothing():  # 리뷰 2 (HTTP)
    cleanup()
    h = guest_token("rt_up")
    before = len(P.list_for_customer(A.USERS["rt_up"]["customer_id"]))
    r = client.post("/api/proposals/upload", content=b"",
                    headers={**h, "X-Filename": "plan.txt", "Content-Type": "application/octet-stream"})
    assert r.status_code == 400, r.text
    assert "글자를 찾지 못했습니다" in r.json()["detail"]
    assert len(P.list_for_customer(A.USERS["rt_up"]["customer_id"])) == before
    cleanup()


def test_login_id_is_trimmed_and_lowercased_over_http():  # 리뷰 1 (HTTP, 실제 사용자 저장소)
    cleanup()
    r = client.post("/api/guest/proposal", json={"login_id": "  RT_Mixed  ", "password": PW, "message": "공연 제안"})
    assert r.status_code == 200, r.text
    assert r.json()["login_id"] == "rt_mixed" and "rt_mixed" in A.USERS
    cleanup()


def test_lockout_on_guest_form_returns_429():  # 리뷰 6: 잠금 분기
    cleanup()
    client.post("/api/guest/proposal", json={"login_id": "rt_lock", "password": PW, "message": "첫 제안"})
    for _ in range(CA.MAX_FAILS):
        r = client.post("/api/guest/proposal", json={"login_id": "rt_lock", "password": "wrong-pass-1", "message": "다시"})
        assert r.status_code == 401, r.status_code
    r = client.post("/api/guest/proposal", json={"login_id": "rt_lock", "password": PW, "message": "다시"})
    assert r.status_code == 429, r.status_code
    assert "분 뒤에 다시 시도" in r.json()["detail"]
    cleanup()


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
