"""설정과 데모 초기화 검사: 부가세율 범위, 확인 문구, 초기화 순서, HTTP 응답. 모든 쓰기는 임시 폴더로 보낸다.

실행: venv/bin/python it_web/tests/test_settings.py
"""

import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.app.use_cases.interactor.settings import SettingsError, SettingsService  # noqa: E402
from apps.event_desk.domain.entities import settings as DS  # noqa: E402


def test_vat_range_and_confirm_phrase():  # 리뷰 1
    assert DS.vat_error(0) is None and DS.vat_error(100) is None
    assert DS.vat_error(-0.1) == "부가세율은 0에서 100 사이여야 합니다."
    assert DS.vat_error(100.5) == "부가세율은 0에서 100 사이여야 합니다."
    assert DS.demo_confirmed(" 초기화 ") and not DS.demo_confirmed("reset") and not DS.demo_confirmed("")


class FakeStore:
    def __init__(self): self.value = 10; self.calls = []
    def load(self): return {"vat_percent": self.value}
    def save_vat(self, v): self.calls.append(("save", v)); self.value = v
    def reset(self): self.calls.append(("settings_reset",)); self.value = 10


class FakeDemo:
    def __init__(self, calls): self.calls = calls
    def backup(self, stamp): self.calls.append(("backup", stamp))
    def reset_proposals(self): self.calls.append(("reset_proposals",))
    def reload_resources(self): self.calls.append(("reload_resources",))
    def clear_last_analyses(self): self.calls.append(("clear_last",))


def make():
    store = FakeStore()
    calls = []
    store_calls = store.calls
    svc = SettingsService(settings=store, demo=FakeDemo(calls), stamp=lambda: "STAMP")
    return svc, store, calls, store_calls


def expect(fn, status, detail):
    try:
        fn()
    except SettingsError as e:  # 리뷰 1: 예외가 실제로 나고, 상태와 문구가 맞아야 한다
        assert (e.status, e.detail) == (status, detail), (e.status, e.detail)
        return
    raise AssertionError("SettingsError expected")


def test_put_validates_before_saving():
    svc, store, _, calls = make()
    expect(lambda: svc.put(150), 400, "부가세율은 0에서 100 사이여야 합니다.")
    assert calls == []
    assert svc.put(15) == {"vat_percent": 15} and calls == [("save", 15)]


def test_reset_order_is_backup_then_reset_then_clear():  # 리뷰 2: 한 기록으로 순서를 본다
    log = []

    class Store(FakeStore):
        def reset(self):
            log.append(("settings_reset",))
            self.value = 10

    class Demo(FakeDemo):
        def __init__(self): super().__init__(log)

    svc = SettingsService(settings=Store(), demo=Demo(), stamp=lambda: "STAMP")
    expect(lambda: svc.reset_demo("reset"), 400, "확인 문구를 정확히 입력해 주세요: 초기화")
    assert log == []
    assert svc.reset_demo(" 초기화 ") == {"ok": True, "backup": "STAMP"}
    assert log == [("backup", "STAMP"), ("reset_proposals",), ("reload_resources",), ("settings_reset",), ("clear_last",)], log


def test_http_settings_and_reset(tmp=None):  # 리뷰 3: HTTP 응답과 파일 쓰기(모두 임시 폴더)
    import core.app as A
    from apps.event_desk.adapters.outbound.repositories import customer_auth as CA
    from apps.event_desk.adapters.outbound.repositories import proposals_db as P
    from fastapi.testclient import TestClient
    base = Path(tempfile.mkdtemp(prefix="settings_http_"))
    P.DB_PATH = base / "p.db"
    P.init_db()
    A.SETTINGS_FILE = base / "settings.json"
    A.BACKUP_DIR = base / "backup"
    A.save_users = lambda: None
    A._save_sessions = lambda: None
    A.SESSIONS_FILE = Path(tempfile.mkdtemp()) / "sessions.json"  # 실제 세션 파일을 건드리지 않는다
    A._save_events = lambda: None
    A.USERS["1"]["password_hash"] = CA.hash_password("set-http-1")
    A.USERS["2"]["password_hash"] = CA.hash_password("set-http-2")
    c = TestClient(A.app)
    assert c.get("/api/settings").status_code == 401
    h = {"X-Session-Token": c.post("/api/login", json={"user_id": "1", "password": "set-http-1"}).json()["token"]}
    assert c.get("/api/settings", headers=h).json() == {"vat_percent": 10}
    assert A.SETTINGS_FILE.exists()  # 없으면 기본값을 쓴다
    r = c.put("/api/settings", json={"vat_percent": 150}, headers=h)
    assert r.status_code == 400 and r.json() == {"detail": "부가세율은 0에서 100 사이여야 합니다."}
    assert c.put("/api/settings", json={"vat_percent": 12}, headers=h).json() == {"vat_percent": 12}
    assert c.post("/api/demo/reset", json={"confirm": "x"}, headers=h).status_code == 400
    ok = c.post("/api/demo/reset", json={"confirm": "초기화"}, headers=h)
    assert ok.status_code == 200 and ok.json()["ok"] is True
    assert c.get("/api/settings", headers=h).json() == {"vat_percent": 10}
    assert any(p.name.startswith("proposals-") for p in A.BACKUP_DIR.iterdir())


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
