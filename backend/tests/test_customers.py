"""고객 관리 검사: 입력 오류 상태 코드와 응답 문구, 유스케이스 흐름, 그리고 HTTP 경로 순서(pending이 {id}보다 먼저).

실행: venv/bin/python it_web/tests/test_customers.py
"""

import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.app.use_cases.interactor.customers import CustomerError, CustomerService  # noqa: E402
from apps.event_desk.domain.entities import customers as DC  # noqa: E402


def test_input_error_status():
    assert DC.input_error_status("고객 이름을 입력해 주세요.") == 400
    assert DC.input_error_status("같은 이름의 고객이 이미 있습니다.") == 409


class FakeBook:
    def __init__(self):
        self.rows = {}
        self.next = 1
    def list_customers(self, uid): return list(self.rows.values())
    def create_customer(self, uid, name, contact, email, note):
        if not name.strip():
            raise ValueError("고객 이름을 입력해 주세요.")
        if any(r["name"] == name.strip() for r in self.rows.values()):
            raise ValueError("같은 이름의 고객이 이미 있습니다.")
        cid = self.next; self.next += 1
        self.rows[cid] = {"id": cid, "name": name.strip(), "contact": contact, "email": email, "note": note}
        return cid
    def get_customer(self, uid, cid): return self.rows.get(cid)
    def update_customer(self, uid, cid, name, contact, email, note):
        if cid not in self.rows:
            return False
        self.rows[cid].update(name=name.strip(), contact=contact)
        return True


def test_create_get_update_flow_and_errors():
    svc = CustomerService(FakeBook())
    created = svc.create("u", " 가나 ", "010", "", "")
    assert created["name"] == "가나"
    try:
        svc.create("u", "가나", "", "", "")
    except CustomerError as e:
        assert (e.status, e.detail) == (409, "같은 이름의 고객이 이미 있습니다.")
    try:
        svc.get("u", 99)
    except CustomerError as e:
        assert (e.status, e.detail) == (404, "고객을 찾을 수 없습니다.")
    assert svc.update("u", created["id"], "가나2", "02", "", "")["name"] == "가나2"


def test_http_route_order_keeps_pending_before_customer_id():  # 리뷰 3: 경로 순서
    import core.app as A
    from apps.event_desk.adapters.outbound.repositories import customer_auth as CA
    from apps.event_desk.adapters.outbound.repositories import proposals_db as P
    from fastapi.testclient import TestClient
    P.DB_PATH = Path(tempfile.mkdtemp(prefix="cust_")) / "p.db"
    P.init_db()
    A.save_users = lambda: None
    A._save_sessions = lambda: None
    A.SESSIONS_FILE = Path(tempfile.mkdtemp()) / "sessions.json"  # 실제 세션 파일을 건드리지 않는다
    A.USERS["1"]["password_hash"] = CA.hash_password("cust-pass-1")
    c = TestClient(A.app)
    h = {"X-Session-Token": c.post("/api/login", json={"user_id": "1", "password": "cust-pass-1"}).json()["token"]}
    assert c.get("/api/customers/pending", headers=h).json() == {"pending": []}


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
