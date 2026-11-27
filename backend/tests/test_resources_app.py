"""자원 유스케이스 검사. 가짜 장부로 오류 문구, 저장 호출, 예시 단가 표시를 본다.

실행: venv/bin/python it_web/tests/test_resources_app.py
"""

import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.app.use_cases.interactor.resources import EquipmentInput, ResourceError, ResourceService, VenueInput  # noqa: E402


class FakeBook:
    def __init__(self):
        self.v = {"대강당": {"capacity": 300, "booked_dates": [], "day_price": 100, "price_is_sample": True}}
        self.e = {"마이크": {"total": 5, "available": 5, "unit_price": 10, "price_is_sample": True}}
        self.saves = 0

    def venues(self, uid): return self.v
    def equipment(self, uid): return self.e
    def put_venue(self, uid, name, record): self.v[name] = record
    def update_venue(self, uid, name, fields): self.v[name].update(fields)
    def put_equipment(self, uid, name, record): self.e[name] = record
    def update_equipment(self, uid, name, fields): self.e[name].update(fields)
    def save(self): self.saves += 1


def expect(fn, status, detail=None):
    try:
        fn()
    except ResourceError as e:
        assert e.status == status, (e.status, e.detail)
        if detail is not None:
            assert e.detail == detail, e.detail
        return
    raise AssertionError(f"ResourceError({status}) expected")


def venue(**kw):
    base = dict(name="새 강당", capacity=10, booked_dates=[], note="", day_price=None)
    base.update(kw)
    return VenueInput(**base)


def test_venue_add_checks_name_duplicate_then_values():
    book = FakeBook()
    svc = ResourceService(book)
    expect(lambda: svc.add_venue("u", venue(name="  ")), 400, "장소 이름을 입력해 주세요.")
    expect(lambda: svc.add_venue("u", venue(name="대강당")), 409, "이미 있는 장소 이름입니다.")
    expect(lambda: svc.add_venue("u", venue(capacity=0)), 400, "수용 인원은 1명 이상이어야 합니다.")
    assert book.saves == 0
    svc.add_venue("u", venue(booked_dates=["2026-12-05", " 2026-12-01 ", "2026-12-05"], note=" 메모 "))
    rec = book.v["새 강당"]
    assert rec["booked_dates"] == ["2026-12-01", "2026-12-05"] and rec["note"] == "메모" and rec["price_is_sample"] is False
    assert book.saves == 1


def test_venue_update_keeps_sample_only_when_price_same():  # 리뷰 2
    book = FakeBook()
    svc = ResourceService(book)
    svc.update_venue("u", "대강당", venue(name=None, day_price=100))
    assert book.v["대강당"]["price_is_sample"] is True
    svc.update_venue("u", "대강당", venue(name=None, day_price=200))
    assert book.v["대강당"]["price_is_sample"] is False
    expect(lambda: svc.update_venue("u", "없음", venue(name=None)), 404, "장소를 찾을 수 없습니다.")


def test_equipment_checks_and_sample_flag():
    book = FakeBook()
    svc = ResourceService(book)
    expect(lambda: svc.add_equipment("u", EquipmentInput(name="마이크", total=1, available=1, note="", unit_price=None)), 409,
           "이미 있는 장비 이름입니다.")
    expect(lambda: svc.update_equipment("u", "마이크", EquipmentInput(name=None, total=2, available=3, note="", unit_price=10)), 400,
           "사용 가능 수량은 보유 수량을 넘을 수 없습니다.")
    svc.update_equipment("u", "마이크", EquipmentInput(name=None, total=5, available=4, note="", unit_price=10))
    assert book.e["마이크"]["price_is_sample"] is True and book.e["마이크"]["available"] == 4
    expect(lambda: svc.update_equipment("u", "없음", EquipmentInput(name=None, total=1, available=1, note="", unit_price=None)),
           404, "장비를 찾을 수 없습니다.")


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
