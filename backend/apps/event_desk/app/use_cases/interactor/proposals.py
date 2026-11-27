"""운영 제안 유스케이스: 목록, 상세, 콜시트, 삭제, 손님 연결, 상태(확정 포함), 담당자, 메모, 할인.
HTTP와 저장소를 모르고 포트만 부른다. 확정은 장소, 날짜, 장비 장부를 함께 바꾼다."""

from typing import Callable

from apps.event_desk.domain.entities import proposals as DP
from apps.event_desk.app.ports.outbound.repository import BookingLedger, OwnerDirectory, ProposalBook, ResourceCatalog


class ProposalError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


class ProposalService:
    def __init__(self, *, book: ProposalBook, ledger: BookingLedger, catalog: ResourceCatalog,
                 owners: OwnerDirectory, callsheet: Callable[[dict], bytes]):
        self._book = book
        self._ledger = ledger
        self._catalog = catalog
        self._owners = owners
        self._callsheet = callsheet

    def _item(self, uid: str, pid: int) -> dict:
        item = self._book.get_for_user(uid, pid)
        if item is None:
            raise ProposalError(404, "제안을 찾을 수 없습니다.")
        return item

    def list(self, uid: str, status: str | None, q: str | None, label: str | None, customer_id: int | None) -> dict:
        items = self._book.list_for_user(uid, status or None, q or None)
        if label:
            items = [i for i in items if i["label"] == label]
        if customer_id is not None:
            items = [i for i in items if i["customer_id"] == customer_id]
        accounts = self._owners.accounts_by_customer()
        for i in items:
            owner = i.get("owner_customer_id")
            i["source_label"] = DP.source_label(owner, accounts.get(owner) if owner else None)
        return {"items": items, "statuses": list(DP.STATUSES)}

    def detail(self, uid: str, pid: int) -> dict:
        return self._item(uid, pid)

    def callsheet(self, uid: str, pid: int) -> bytes:
        return self._callsheet(self._item(uid, pid))

    def delete(self, uid: str, pid: int) -> None:
        if not self._book.delete_for_user(uid, pid):
            raise ProposalError(404, "제안을 찾을 수 없습니다.")

    def link_customer(self, uid: str, pid: int, customer_id: int | None) -> dict:
        try:
            ok = self._book.set_proposal_customer(uid, pid, customer_id)
        except ValueError as e:
            raise ProposalError(400, str(e))
        if not ok:
            raise ProposalError(404, "제안을 찾을 수 없습니다.")
        return self._item(uid, pid)

    def set_status(self, uid: str, pid: int, status: str) -> dict:
        if status not in DP.STATUSES:
            raise ProposalError(400, "허용되지 않은 상태입니다.")
        item = self._item(uid, pid)
        if status == "확정":
            self._confirm(uid, pid, item)
        else:
            self._ledger.unbook(uid, pid)
            self._ledger.release_equipment(uid, pid)
        try:
            self._book.set_status(uid, pid, status)
        except ValueError as e:
            raise ProposalError(400, str(e))
        return self._item(uid, pid)

    def _confirm(self, uid: str, pid: int, item: dict) -> None:
        """확정: 장소와 날짜를 예약 장부에 잡고, 장비 수량을 날짜별로 기록한다. 막히면 확정하지 않는다."""
        ext = item["result"].get("extraction") or {}
        date = DP.parse_event_date(ext.get("일정", ""))
        equipment = self._catalog.equipment_available(uid)
        reserved = {n: self._ledger.equipment_reserved(uid, n, date, pid) for n in equipment} if date else {}
        plan = DP.plan_confirmation(ext, date, self._catalog.venue_booked_dates(uid), equipment, reserved)
        if isinstance(plan, DP.Rejection):
            raise ProposalError(plan.status, plan.detail)
        try:
            self._ledger.book(uid, pid, plan.venue, date)
        except ValueError as e:
            raise ProposalError(409, str(e))
        self._ledger.set_equipment(uid, pid, [(name, date, qty) for name, qty in plan.need.items()])

    def set_assignee(self, uid: str, pid: int, name: str) -> dict:
        if not self._book.set_assignee(uid, pid, name):
            raise ProposalError(404, "제안을 찾을 수 없습니다.")
        return self._item(uid, pid)

    def add_note(self, uid: str, pid: int, text: str, to_customer: bool) -> dict:
        try:
            ok = self._book.add_note(uid, pid, text, to_customer)
        except ValueError as e:
            raise ProposalError(400, str(e))
        if not ok:
            raise ProposalError(404, "제안을 찾을 수 없습니다.")
        return self._item(uid, pid)

    def set_discount(self, uid: str, pid: int, percent: float) -> None:
        try:
            ok = self._book.set_discount(uid, pid, percent)
        except ValueError as e:
            raise ProposalError(400, str(e))
        if not ok:
            raise ProposalError(404, "제안을 찾을 수 없습니다.")
