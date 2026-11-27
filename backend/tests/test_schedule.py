"""일정과 대기열 규칙·유스케이스 검사. 가짜 포트를 쓴다.

실행: venv/bin/python it_web/tests/test_schedule.py
"""

import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.app.use_cases.interactor.schedule import ScheduleService  # noqa: E402
from apps.event_desk.domain.entities import schedule as DS  # noqa: E402


def test_queue_issue_kinds_and_sort():  # 리뷰 1
    checks = [{"구분": "안내"}, {"구분": "부족"}, {"구분": "위반"}]
    assert [c["구분"] for c in DS.queue_issues(checks)] == ["부족", "위반"]
    items = [{"id": 1, "issues": [{"구분": "부족"}]}, {"id": 2, "issues": [{"구분": "위반"}]}, {"id": 0, "issues": [{"구분": "부족"}]}]
    assert [i["id"] for i in sorted(items, key=DS.queue_sort_key)] == [2, 0, 1]


def test_excluded_statuses():
    assert DS.QUEUE_EXCLUDED == ("확정", "반려")


class FakeBook:
    def __init__(self, rows): self.rows = rows
    def list_for_user(self, uid, status, q): return [dict(r) for r in self.rows.values()]
    def get_for_user(self, uid, pid): return dict(self.rows[pid])


class FakeLedger:
    def list_bookings(self, uid): return [{"proposal_id": 1, "date": "2026-12-01"}]
    def list_equipment_bookings(self, uid): return []


class FakeResources:
    def venues(self, uid): return {"대강당": {}}
    def equipment(self, uid): return {"무선 마이크": {"available": 5}}


def row(pid, status, checks, message="문의"):
    return {"id": pid, "status": status, "label": "", "message": message, "assignee": "",
            "result": {"extraction": {"장소": "대강당", "일정": "12월 5일", "장비목록": ["무선 마이크 2개"]}, "checks": checks}}


def test_queue_excludes_confirmed_and_rejected_and_keeps_issue_items():  # 리뷰 2
    rows = {1: row(1, "접수", [{"구분": "부족"}]), 2: row(2, "확정", [{"구분": "위반"}]),
            3: row(3, "반려", [{"구분": "위반"}]), 4: row(4, "보류", []), 5: row(5, "검토 중", [{"구분": "위반"}])}
    svc = ScheduleService(book=FakeBook(rows), ledger=FakeLedger(), resources=FakeResources())
    assert [i["id"] for i in svc.queue("u")["items"]] == [5, 1]


def test_calendar_item_shape_and_defaults():
    rows = {1: row(1, "접수", [], message="x" * 100)}
    svc = ScheduleService(book=FakeBook(rows), ledger=FakeLedger(), resources=FakeResources())
    out = svc.calendar("u")
    item = out["items"][0]
    assert item["date"] == "2026-12-05" and item["label"] == "빈값" and len(item["message"]) == 80
    assert item["equipment"][0]["name"] == "무선 마이크" and item["venue"] == "대강당"
    assert out["bookings"] == [{"proposal_id": 1, "date": "2026-12-01"}]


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
