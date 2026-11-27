"""대시보드 계산 규칙과 유스케이스 검사. 가짜 포트를 쓴다.

실행: venv/bin/python it_web/tests/test_dashboard.py
"""

import datetime
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.app.use_cases.interactor.dashboard import DashboardService  # noqa: E402
from apps.event_desk.domain.entities import dashboard as DB  # noqa: E402


def test_confirm_rate_excludes_rejected_and_rounds():  # 리뷰 1
    rows = [{"status": "확정"}, {"status": "접수"}, {"status": "반려"}]
    assert DB.confirm_rate(rows) == 50  # 확정 1 / (확정+접수) 2
    assert DB.confirm_rate([{"status": "반려"}]) == 0


def test_equipment_load_sorts_by_booked_and_counts_only_future():
    booked = [{"name": "마이크", "qty": 2, "date": "2026-12-01"}, {"name": "마이크", "qty": 1, "date": "2020-01-01"},
              {"name": "믹서", "qty": 3, "date": "2026-12-02"}]
    avail = {"마이크": {"available": 5}, "믹서": {"available": 1}, "스피커": {"available": 2}}
    rows = DB.equipment_load(booked, avail, "2026-11-27")
    assert [r["name"] for r in rows] == ["믹서", "마이크", "스피커"]
    assert rows[1]["booked"] == 2


def test_booked_days_counts_from_today():
    assert DB.booked_days(["2026-11-01", "2026-12-01"], "2026-11-27") == 1


class FakeBook:
    def __init__(self, rows): self.rows = rows
    def list_for_user(self, uid, s, q): return [dict(r) for r in self.rows.values()]
    def get_for_user(self, uid, pid): return dict(self.rows[pid])


class FakeLedger:
    def list_bookings(self, uid): return [{"date": "2026-12-01", "proposal_id": 1, "venue": "야외"}]
    def list_equipment_bookings(self, uid): return []


class FakeResources:
    def venues(self, uid): return {"야외": {"booked_dates": ["2026-12-01"]}}
    def equipment(self, uid): return {"마이크": {"available": 4}}


class FakeTasks:
    def open_tasks(self, uid): return [{"due": "2020-01-01"}, {"due": ""}]


class FakeCustomers:
    def list_customers(self, uid): return [{"id": 7, "name": "가나"}]


def test_summary_counts_and_late_tasks():  # 리뷰 2
    rows = {1: {"id": 1, "status": "접수", "created_at": datetime.datetime(2026, 11, 3).timestamp(),
                "result": {"checks": [{"구분": "부족"}]}},
            2: {"id": 2, "status": "확정", "created_at": datetime.datetime(2026, 10, 3).timestamp(),
                "result": {"checks": []}}}
    svc = DashboardService(book=FakeBook(rows), ledger=FakeLedger(), resources=FakeResources(), tasks=FakeTasks(),
                           customers=FakeCustomers(), quote_for=lambda uid, item: {"total": 100, "sample_price": True},
                           report_xlsx=lambda *a: b"x", today=lambda: datetime.date(2026, 11, 27))
    s = svc.summary("u")
    assert s["month"] == "2026-11" and s["this_month"] == 1 and s["total"] == 2
    assert s["needs_check"] == 1 and s["confirmed"] == 1 and s["expected_total"] == 100 and s["expected_is_sample"] is True
    assert s["upcoming_bookings"] == 1 and s["tasks_late"] == 1 and s["tasks_open"] == 2
    assert s["venues"] == [{"name": "야외", "booked_days": 1}]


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
