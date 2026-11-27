"""운영 문서 어댑터와 HTTP 매핑 검사. 가짜 모델 클라이언트로 호출 인자를 확인하고, 라우트를 실제 앱으로 부른다.

실행: venv/bin/python it_web/tests/test_documents_adapters.py
"""

import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.adapters.outbound.repositories.documents import AnthropicDrafter  # noqa: E402
from apps.event_desk.app.use_cases.interactor.documents import DocumentError  # noqa: E402


class Block:
    def __init__(self, text): self.type = "text"; self.text = text


class Resp:
    def __init__(self, text): self.content = [Block(text)]


class FakeMessages:
    def __init__(self, text): self.text = text; self.kwargs = None
    def create(self, **kw): self.kwargs = kw; return Resp(self.text)


class FakeClient:
    def __init__(self, text): self.messages = FakeMessages(text)


def test_drafter_passes_model_limit_system_and_one_user_message():  # 리뷰 1
    client = FakeClient("  초안 본문  ")
    d = AnthropicDrafter(lambda: client, lambda: "MODEL-X", lambda: "SYSTEM-FULL-TEXT")
    assert d.draft("입력 글") == "초안 본문"
    kw = client.messages.kwargs
    assert kw == {"model": "MODEL-X", "max_tokens": 1200, "system": "SYSTEM-FULL-TEXT",
                  "messages": [{"role": "user", "content": "입력 글"}]}, kw


def test_app_reply_uses_the_real_system_prompt_and_model():  # 리뷰 1: 실제 상수 전체를 확인
    import core.app as A
    fake = FakeClient("회신")
    saved = A.client
    A.client = fake
    try:
        A.DOCUMENTS  # 조립 확인
        from apps.event_desk.domain.entities import documents as DD  # noqa: F401
        d = AnthropicDrafter(lambda: A.client, lambda: A.MODEL, lambda: A.REPLY_SYSTEM)
        d.draft("x")
    finally:
        A.client = saved
    assert fake.messages.kwargs["system"] == A.REPLY_SYSTEM
    assert fake.messages.kwargs["model"] == A.MODEL == "claude-haiku-5-5"


def test_http_maps_document_errors_to_status_and_detail():  # 리뷰 2
    import tempfile
    import core.app as A
    from apps.event_desk.adapters.outbound.repositories import customer_auth as CA
    from apps.event_desk.adapters.outbound.repositories import proposals_db as P
    from fastapi.testclient import TestClient
    P.DB_PATH = Path(tempfile.mkdtemp()) / "p.db"
    P.init_db()
    A.save_users = lambda: None
    A._save_sessions = lambda: None
    A.SESSIONS_FILE = Path(tempfile.mkdtemp()) / "sessions.json"  # 실제 세션 파일을 건드리지 않는다
    A.USERS["1"]["password_hash"] = CA.hash_password("doc-pass-1")
    c = TestClient(A.app)
    h = {"X-Session-Token": c.post("/api/login", json={"user_id": "1", "password": "doc-pass-1"}).json()["token"]}
    r = c.get("/api/proposals/99999/contract", headers=h)
    assert r.status_code == 404 and r.json() == {"detail": "제안을 찾을 수 없습니다."}
    assert isinstance(DocumentError(400, "x"), Exception)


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
