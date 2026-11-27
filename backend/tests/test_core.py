"""핵심 규칙 자동 검사. LLM을 부르지 않고, 실제 데이터 파일과 DB는 건드리지 않는다.

실행: venv/bin/python it_web/tests/test_core.py
모든 검사가 통과하면 "모두 통과"를 출력하고, 실패하면 어느 검사가 깨졌는지 보여 준다.
"""

import json
import os
import shutil
import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # it_web을 import 경로에 둔다

import core.app as A
from apps.event_desk.adapters.outbound.repositories import proposals_db as P  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="core_test_"))
# 실제 파일이 아니라 임시 경로를 쓰도록 바꾼다.
P.DB_PATH = TMP / "proposals.db"
P.init_db()
A.EVENTS_FILE = TMP / "events_db.json"
shutil.copy2(A.DEMO_SEED, A.EVENTS_FILE)
A.SETTINGS_FILE = TMP / "settings.json"
A.SETTINGS_FILE.write_text(json.dumps({"vat_percent": 10}), encoding="utf-8")
A.BACKUP_DIR = TMP / "backup"
A.SESSIONS_FILE = TMP / "sessions.json"  # 테스트 로그인이 실제 세션 파일에 남지 않게 한다

client = TestClient(A.app)
from apps.event_desk.adapters.outbound.repositories import customer_auth as _CA  # noqa: E402
A.USERS["1"]["password_hash"] = _CA.hash_password("core-test-pw-1")
A.USERS["2"]["password_hash"] = _CA.hash_password("core-test-pw-2")
TOKEN = client.post("/api/login", json={"user_id": "1", "password": "core-test-pw-1"}).json()["token"]
H = {"X-Session-Token": TOKEN}
H2 = {"X-Session-Token": client.post("/api/login", json={"user_id": "2", "password": "core-test-pw-2"}).json()["token"]}


def new_proposal(venue: str, date: str, equipment: list[str] | None = None, label: str = "공연") -> int:
    ext = {"장소": venue, "일정": date, "장비목록": equipment or []}
    return P.create("1", f"{venue} {date} 테스트", {"label": label, "reply": "r", "extraction": ext, "checks": []})


def set_status(pid: int, status: str):
    return client.post(f"/api/proposals/{pid}/status", json={"status": status}, headers=H)


def test_status_flow_and_history():
    pid = new_proposal("소극장", "12월 20일")
    assert set_status(pid, "검토 중").status_code == 200
    assert set_status(pid, "없는상태").status_code == 400
    kinds = [h["detail"] for h in P.get_for_user("1", pid)["history"]]
    assert any("검토 중" in d for d in kinds), kinds


def test_confirm_requires_venue_and_date():
    pid = P.create("1", "날짜 없음", {"label": "공연", "reply": "r", "extraction": {"장소": "소극장", "일정": "다음 주"}})
    r = set_status(pid, "확정")
    assert r.status_code == 400, r.status_code


def test_double_booking_is_refused():
    a = new_proposal("소극장", "12월 21일")
    b = new_proposal("소극장", "12월 21일")
    assert set_status(a, "확정").status_code == 200
    r = set_status(b, "확정")
    assert r.status_code == 409, r.status_code
    set_status(a, "접수")  # 해제
    assert set_status(b, "확정").status_code == 200


def test_internal_booking_blocks_confirm():
    pid = new_proposal("대강당", "12월 5일")  # 샘플 데이터에 사내 예약이 있다
    assert set_status(pid, "확정").status_code == 409


def test_equipment_reservation_limits():
    # 소극장 대신 야외 광장을 써서 장소 충돌과 섞이지 않게 한다. 무선 마이크 재고는 사용 가능 5개다.
    a = new_proposal("야외 광장", "12월 22일", ["무선 마이크 4개"])
    b = new_proposal("다목적홀", "12월 22일", ["무선 마이크 2개"])
    assert set_status(a, "확정").status_code == 200
    r = set_status(b, "확정")
    assert r.status_code == 409 and "남은 수량" in r.json()["detail"], r.json()
    set_status(a, "접수")
    assert set_status(b, "확정").status_code == 200
    set_status(b, "접수")


def test_quote_math_with_vat_and_discount():
    A.EVENTS["1"]["venues"]["소극장"]["day_price"] = 300000
    A.EVENTS["1"]["equipment"]["무선 마이크"]["unit_price"] = 5000
    pid = new_proposal("소극장", "12월 23일", ["무선 마이크 4개"])
    item = P.get_for_user("1", pid)
    q = A.build_quote("1", item)
    assert q["subtotal"] == 320000 and q["discount"] == 0 and q["vat"] == 32000 and q["total"] == 352000, q
    assert client.post(f"/api/proposals/{pid}/discount", json={"percent": 10}, headers=H).status_code == 200
    q = A.build_quote("1", P.get_for_user("1", pid))
    assert q["discount"] == 32000 and q["supply"] == 288000 and q["total"] == 316800, q
    assert client.post(f"/api/proposals/{pid}/discount", json={"percent": 120}, headers=H).status_code == 400


def test_unregistered_equipment_is_listed_not_priced():
    pid = new_proposal("소극장", "12월 24일", ["우주선 1대"])
    q = A.build_quote("1", P.get_for_user("1", pid))
    assert any("우주선" in m for m in q["missing"]), q["missing"]
    assert not q["complete"]


def test_customer_names_unique_and_owner_only():
    cid = P.create_customer("1", "검사 고객", "", "", "")
    try:
        P.create_customer("1", "검사 고객", "", "", "")
        raise AssertionError("같은 이름을 두 번 만들었다")
    except ValueError:
        pass
    pid = new_proposal("소극장", "12월 25일")
    assert client.post(f"/api/proposals/{pid}/customer", json={"customer_id": cid}, headers=H).status_code == 200
    assert client.get(f"/api/customers/{cid}", headers=H2).status_code == 404
    assert client.post(f"/api/proposals/{pid}/customer", json={"customer_id": cid}, headers=H2).status_code == 404


def test_checklist_only_after_confirm():
    pid = new_proposal("소극장", "12월 26일")
    assert client.get(f"/api/proposals/{pid}/checklist", headers=H).json()["confirmed"] is False
    set_status(pid, "확정")
    d = client.get(f"/api/proposals/{pid}/checklist", headers=H).json()
    assert d["confirmed"] and len(d["items"]) == 6 and d["items"][0]["due"] == "2026-12-26", d["items"][:1]
    set_status(pid, "접수")


def test_resource_validation():
    bad_date = client.put("/api/resources/venues/%EC%86%8C%EA%B7%B9%EC%9E%A5",
                          json={"capacity": 80, "booked_dates": ["2026-13-01"], "note": ""}, headers=H)
    assert bad_date.status_code == 400
    over = client.put("/api/resources/equipment/%EB%AC%B4%EC%84%A0%20%EB%A7%88%EC%9D%B4%ED%81%AC",
                      json={"total": 3, "available": 5, "note": ""}, headers=H)
    assert over.status_code == 400


def test_sample_price_flag():
    pid = new_proposal("소극장", "12월 27일", ["무선 마이크 1개"])
    A.EVENTS["1"]["equipment"]["무선 마이크"]["price_is_sample"] = True
    assert A.build_quote("1", P.get_for_user("1", pid))["sample_price"] is True
    A.EVENTS["1"]["equipment"]["무선 마이크"]["price_is_sample"] = False


def test_delete_is_owner_only_and_clears_history():
    pid = new_proposal("소극장", "12월 28일")
    assert client.delete(f"/api/proposals/{pid}", headers=H2).status_code == 404
    assert client.delete(f"/api/proposals/{pid}", headers=H).status_code == 200
    assert P.get_for_user("1", pid) is None


def test_demo_reset_restores_seed():
    pid = new_proposal("소극장", "12월 29일")
    A.EVENTS["1"]["venues"]["소극장"]["day_price"] = 1
    assert client.post("/api/demo/reset", json={"confirm": "아니오"}, headers=H).status_code == 400
    assert client.post("/api/demo/reset", json={"confirm": "초기화"}, headers=H).status_code == 200
    assert P.get_for_user("1", pid) is None
    assert A.EVENTS["1"]["venues"]["소극장"]["day_price"] == 300000
    assert json.loads(A.SETTINGS_FILE.read_text(encoding="utf-8"))["vat_percent"] == 10


TESTS = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]


def main() -> int:
    failed = 0
    for fn in TESTS:
        try:
            fn()
            print(f"통과  {fn.__name__}")
        except Exception:
            failed += 1
            print(f"실패  {fn.__name__}")
            traceback.print_exc()
    shutil.rmtree(TMP, ignore_errors=True)
    print("모두 통과" if not failed else f"{failed}개 실패")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
