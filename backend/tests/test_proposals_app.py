"""운영 제안 유스케이스 검사. 가짜 포트로 호출 순서와 응답 오류를 본다.

실행: venv/bin/python it_web/tests/test_proposals_app.py
"""

import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.event_desk.app.use_cases.interactor.proposals import ProposalError, ProposalService  # noqa: E402

LOG: list = []


class FakeBook:
    def __init__(self, rows):
        self.rows = rows  # pid -> 기록
    def list_for_user(self, uid, status, q):
        return [dict(r) for r in self.rows.values() if not status or r["status"] == status]
    def get_for_user(self, uid, pid):
        return dict(self.rows[pid]) if pid in self.rows else None
    def delete_for_user(self, uid, pid):
        if pid not in self.rows:
            return False
        self.rows.pop(pid); LOG.append(("delete", pid)); return True
    def set_status(self, uid, pid, status):
        LOG.append(("status", pid, status)); self.rows[pid]["status"] = status; return True
    def set_assignee(self, uid, pid, name): return pid in self.rows
    def add_note(self, uid, pid, text, to_customer):
        if not text.strip():
            raise ValueError("메모 내용을 입력해 주세요.")
        return pid in self.rows
    def set_discount(self, uid, pid, percent):
        if not 0 <= percent <= 100:
            raise ValueError("할인율은 0에서 100 사이여야 합니다.")
        return pid in self.rows
    def set_proposal_customer(self, uid, pid, customer_id): return pid in self.rows


class FakeLedger:
    conflict = False
    seen_exclude = []

    def book(self, uid, pid, venue, date):
        if self.conflict:
            raise ValueError("이미 다른 제안이 이 장소와 날짜를 잡았습니다.")
        LOG.append(("book", pid, venue, date))
    def unbook(self, uid, pid): LOG.append(("unbook", pid))
    def release_equipment(self, uid, pid): LOG.append(("release", pid))
    def set_equipment(self, uid, pid, requests): LOG.append(("equipment", pid, list(requests)))
    def equipment_reserved(self, uid, name, date, exclude_pid):
        FakeLedger.seen_exclude.append(exclude_pid)
        return 0


class FakeCatalog:
    def venue_booked_dates(self, uid): return {"야외 광장": [], "대강당": ["2026-12-05"]}
    def equipment_available(self, uid): return {"무선 마이크": 5}


class FakeOwners:
    def accounts_by_customer(self): return {"C-1": {"org_name": "가나"}}


def make(rows, ledger=None):
    LOG.clear()
    book = FakeBook(rows)
    svc = ProposalService(book=book, ledger=ledger or FakeLedger(), catalog=FakeCatalog(), owners=FakeOwners(),
                          callsheet=lambda item: b"xlsx")
    return svc, book


def row(pid, status="접수", owner=None, ext=None, label="공연"):
    return {"id": pid, "status": status, "label": label, "message": "m", "owner_customer_id": owner,
            "customer_id": None, "result": {"extraction": ext or {}}}


def expect(fn, status, detail=None):
    try:
        fn()
    except ProposalError as e:
        assert e.status == status, (e.status, e.detail)
        if detail is not None:
            assert e.detail == detail, e.detail
        return
    raise AssertionError(f"ProposalError({status}) expected")


def test_confirm_books_then_records_equipment_then_sets_status():  # 리뷰 3: 확정 순서
    svc, _ = make({1: row(1, ext={"장소": "야외 광장", "일정": "12월 1일", "장비목록": ["무선 마이크 2개"]})})
    out = svc.set_status("u", 1, "확정")
    assert out["status"] == "확정"
    assert LOG == [("book", 1, "야외 광장", "2026-12-01"), ("equipment", 1, [("무선 마이크", "2026-12-01", 2)]),
                   ("status", 1, "확정")], LOG


def test_confirm_excludes_the_proposal_itself_from_reserved_counts():  # 리뷰 4
    FakeLedger.seen_exclude.clear()
    svc, _ = make({7: row(7, ext={"장소": "야외 광장", "일정": "12월 1일", "장비목록": ["무선 마이크 1개"]})})
    svc.set_status("u", 7, "확정")
    assert FakeLedger.seen_exclude and all(x == 7 for x in FakeLedger.seen_exclude), FakeLedger.seen_exclude


def test_ledger_booking_conflict_is_409_and_writes_nothing_more():  # 리뷰 4
    ledger = FakeLedger()
    ledger.conflict = True
    svc, book = make({1: row(1, ext={"장소": "야외 광장", "일정": "12월 1일"})}, ledger=ledger)
    expect(lambda: svc.set_status("u", 1, "확정"), 409, "이미 다른 제안이 이 장소와 날짜를 잡았습니다.")
    assert LOG == [] and book.rows[1]["status"] == "접수"


def test_rejected_confirm_changes_nothing():  # 리뷰 3: 거절되면 장부도 상태도 그대로
    svc, book = make({1: row(1, ext={"장소": "대강당", "일정": "12월 5일"})})
    expect(lambda: svc.set_status("u", 1, "확정"), 409)
    assert LOG == [] and book.rows[1]["status"] == "접수"


def test_non_confirm_releases_before_status():
    svc, _ = make({1: row(1, status="확정")})
    svc.set_status("u", 1, "보류")
    assert LOG == [("unbook", 1), ("release", 1), ("status", 1, "보류")], LOG


def test_invalid_status_is_rejected_before_lookup():
    svc, _ = make({})
    expect(lambda: svc.set_status("u", 999, "없음"), 400, "허용되지 않은 상태입니다.")


def test_missing_proposal_is_404():
    svc, _ = make({})
    expect(lambda: svc.set_status("u", 9, "접수"), 404, "제안을 찾을 수 없습니다.")
    expect(lambda: svc.delete("u", 9), 404, "제안을 찾을 수 없습니다.")
    expect(lambda: svc.callsheet("u", 9), 404, "제안을 찾을 수 없습니다.")


def test_list_adds_source_label_and_filters_by_label():  # 리뷰 2
    svc, _ = make({1: row(1, owner="C-1"), 2: row(2, owner=None, label="판매")})
    items = svc.list("u", None, None, "공연", None)["items"]
    assert [i["id"] for i in items] == [1] and items[0]["source_label"] == "손님 · 가나"
    everything = svc.list("u", None, None, None, None)["items"]
    assert {i["id"]: i["source_label"] for i in everything} == {1: "손님 · 가나", 2: "운영팀 입력"}


def test_note_and_discount_errors_keep_their_messages():
    svc, _ = make({1: row(1)})
    expect(lambda: svc.add_note("u", 1, "   ", False), 400, "메모 내용을 입력해 주세요.")
    expect(lambda: svc.set_discount("u", 1, 150), 400, "할인율은 0에서 100 사이여야 합니다.")
    svc.set_discount("u", 1, 10)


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
