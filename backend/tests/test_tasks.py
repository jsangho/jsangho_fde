"""할 일 규칙과 유스케이스 검사: 기한 기본값, 담당자 오류 코드, 확정 전후 체크리스트, 오류 문구. 가짜 저장소를 쓴다.

실행: venv/bin/python it_web/tests/test_tasks.py
"""

import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.app.use_cases.interactor.tasks import TaskError, TaskService  # noqa: E402
from apps.event_desk.domain.entities import tasks as DT  # noqa: E402


def test_event_due_prefers_booking_then_schedule():  # 리뷰 1
    bookings = [{"proposal_id": 2, "date": "2026-12-09"}, {"proposal_id": 1, "date": "2026-12-01"}]
    assert DT.event_due(bookings, 1, "12월 5일") == "2026-12-01"
    assert DT.event_due(bookings, 3, "12월 5일") == "2026-12-05"
    assert DT.event_due(bookings, 3, "없음") == ""


def test_staff_error_status_codes():  # 리뷰 2
    assert DT.staff_error_status("담당자 이름을 입력해 주세요.") == 400
    assert DT.staff_error_status("같은 이름의 담당자가 이미 있습니다.") == 409


class FakeBook:
    def __init__(self, rows): self.rows = rows
    def get_for_user(self, uid, pid): return self.rows.get(pid)


class FakeLedger:
    def list_bookings(self, uid): return [{"proposal_id": 1, "date": "2026-12-01"}]


class FakeStore:
    def __init__(self):
        self.calls = []
        self.items = []
        self.staff = []
        self.fail_add = None
    def ensure_default(self, uid, pid, due): self.calls.append(("ensure", pid, due))
    def checklist_for(self, uid, pid): return list(self.items)
    def add_item(self, uid, pid, text, owner, due):
        if self.fail_add:
            raise self.fail_add
        self.items.append({"text": text}); return 1
    def update_item(self, uid, item_id, done, owner, due): return item_id == 1
    def delete_item(self, uid, item_id): return item_id == 1
    def open_tasks(self, uid): return []
    def list_staff(self, uid): return list(self.staff)
    def add_staff(self, uid, name, role):
        if not name.strip():
            raise ValueError("담당자 이름을 입력해 주세요.")
        self.staff.append(name)
    def delete_staff(self, uid, staff_id): return staff_id == 1


def make(rows):
    store = FakeStore()
    return TaskService(book=FakeBook(rows), ledger=FakeLedger(), store=store), store


def expect(fn, status, detail=None):
    try:
        fn()
    except TaskError as e:
        assert e.status == status, (e.status, e.detail)
        if detail is not None:
            assert e.detail == detail, e.detail
        return
    raise AssertionError(f"TaskError({status}) expected")


def test_checklist_not_confirmed_returns_empty_and_writes_nothing():  # 리뷰 3
    svc, store = make({1: {"id": 1, "status": "접수", "result": {"extraction": {}}}})
    assert svc.checklist("u", 1) == {"confirmed": False, "items": [], "staff": []}
    assert store.calls == []


def test_checklist_confirmed_creates_defaults_with_event_due():
    svc, store = make({1: {"id": 1, "status": "확정", "result": {"extraction": {"일정": "12월 5일"}}}})
    out = svc.checklist("u", 1)
    assert out["confirmed"] is True and store.calls == [("ensure", 1, "2026-12-01")]


def test_item_and_staff_errors_keep_messages():
    svc, store = make({})
    expect(lambda: svc.checklist("u", 9), 404, "제안을 찾을 수 없습니다.")
    store.fail_add = LookupError("제안을 찾을 수 없습니다.")
    expect(lambda: svc.add_item("u", 9, "x", "", ""), 404, "제안을 찾을 수 없습니다.")
    store.fail_add = ValueError("할 일 내용을 입력해 주세요.")
    expect(lambda: svc.add_item("u", 9, " ", "", ""), 400, "할 일 내용을 입력해 주세요.")
    expect(lambda: svc.update_item("u", 2, True, None, None), 404, "할 일을 찾을 수 없습니다.")
    expect(lambda: svc.delete_item("u", 2), 404, "할 일을 찾을 수 없습니다.")
    expect(lambda: svc.add_staff("u", " ", ""), 400, "담당자 이름을 입력해 주세요.")
    expect(lambda: svc.delete_staff("u", 2), 404, "담당자를 찾을 수 없습니다.")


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
