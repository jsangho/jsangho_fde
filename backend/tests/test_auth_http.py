"""로그인 세션의 HTTP 검사: 로그아웃, 내 정보, 만료 문구와 저장 파일에서 지워지는지. 세션 파일은 임시 폴더.

실행: venv/bin/python it_web/tests/test_auth_http.py
"""

import json
import sys
import tempfile
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core.app as A
from apps.event_desk.adapters.outbound.repositories import customer_auth as CA  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

BASE = Path(tempfile.mkdtemp(prefix="auth_http_"))
A.SESSIONS_FILE = BASE / "sessions.json"
A.save_users = lambda: None
A.USERS["1"]["password_hash"] = CA.hash_password("auth-http-1")
client = TestClient(A.app)


def login():
    return client.post("/api/login", json={"user_id": "1", "password": "auth-http-1"}).json()["token"]


def test_logout_drops_token_from_memory_and_file():
    tok = login()
    assert json.loads(A.SESSIONS_FILE.read_text(encoding="utf-8")).get(tok) == "1"
    assert client.post("/api/logout", headers={"X-Session-Token": tok}).json() == {"ok": True}
    assert tok not in A.SESSIONS
    assert tok not in json.loads(A.SESSIONS_FILE.read_text(encoding="utf-8"))
    assert client.get("/api/me", headers={"X-Session-Token": tok}).status_code == 401
    assert client.post("/api/logout").json() == {"ok": True}  # 토큰이 없어도 200


def test_expired_session_gets_message_and_is_removed_from_file():
    tok = login()
    A.SESSIONS[tok].last_seen = time.time() - A.SESSION_IDLE_SECONDS - 60
    r = client.get("/api/me", headers={"X-Session-Token": tok})
    assert r.status_code == 401 and r.json() == {"detail": "오랫동안 쓰지 않아 로그아웃되었습니다. 다시 로그인해 주세요."}
    assert tok not in A.SESSIONS and tok not in json.loads(A.SESSIONS_FILE.read_text(encoding="utf-8"))


def test_me_returns_session_view():
    tok = login()
    body = client.get("/api/me", headers={"X-Session-Token": tok}).json()
    assert body["user_id"] == "1" and body["role"] == "staff" and body["customer_id"] is None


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
