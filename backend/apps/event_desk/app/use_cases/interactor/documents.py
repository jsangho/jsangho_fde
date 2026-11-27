"""운영 문서 유스케이스: 견적, 견적 엑셀, 계약서, 청구서, 회신 문안.
HTTP, 저장소, 설정 파일, 모델 호출을 직접 하지 않고 포트만 부른다. 확정된 제안만 계약서와 청구서를 만든다."""

import datetime
from typing import Callable

from apps.event_desk.domain.entities import documents as DD
from apps.event_desk.app.ports.outbound.repository import BookingLedger, CustomerDirectory, Drafter, ProposalBook, ResourceCatalog, Settings


class DocumentError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


class DocumentService:
    def __init__(self, *, book: ProposalBook, ledger: BookingLedger, catalog: ResourceCatalog,
                 customers: CustomerDirectory, settings: Settings, drafter: Drafter,
                 quote_xlsx: Callable[[dict, dict], bytes], today: Callable[[], datetime.date]):
        self._book = book
        self._ledger = ledger
        self._catalog = catalog
        self._customers = customers
        self._settings = settings
        self._drafter = drafter
        self._quote_xlsx = quote_xlsx
        self._today = today

    def _item(self, uid: str, pid: int) -> dict:
        item = self._book.get_for_user(uid, pid)
        if item is None:
            raise DocumentError(404, "제안을 찾을 수 없습니다.")
        return item

    def quote_for(self, uid: str, item: dict) -> dict:
        """제안 기록 한 건의 견적 초안. 대시보드와 다른 화면도 이 계산을 쓴다."""
        return DD.compute_quote(item["result"].get("extraction") or {}, item["status"], item.get("discount_percent"),
                                self._catalog.venue_prices(uid), self._catalog.equipment_prices(uid),
                                self._settings.vat_setting())

    def quote(self, uid: str, pid: int) -> dict:
        return self.quote_for(uid, self._item(uid, pid))

    def quote_xlsx(self, uid: str, pid: int) -> bytes:
        item = self._item(uid, pid)
        return self._quote_xlsx(item, self.quote_for(uid, item))

    def _confirmed(self, uid: str, pid: int, what: str) -> dict:
        item = self._item(uid, pid)
        if item["status"] != "확정":
            raise DocumentError(400, f"확정된 제안만 {what}를 만들 수 있습니다. 먼저 제안을 확정해 주세요.")
        return item

    def _customer(self, uid: str, item: dict) -> dict | None:
        return self._customers.get_customer(uid, item["customer_id"]) if item.get("customer_id") else None

    def contract(self, uid: str, pid: int) -> dict:
        item = self._confirmed(uid, pid, "계약서")
        quote = self.quote_for(uid, item)
        customer = self._customer(uid, item)
        bookings = [b for b in self._ledger.list_bookings(uid) if b["proposal_id"] == pid]
        equip = [e for e in self._ledger.list_equipment_bookings(uid) if e["proposal_id"] == pid]
        return DD.contract_body(pid, item, quote, customer, bookings, equip, self._settings.vat_setting())

    def invoice(self, uid: str, pid: int) -> dict:
        item = self._confirmed(uid, pid, "청구서")
        quote = self.quote_for(uid, item)
        customer = self._customer(uid, item)
        bookings = [b for b in self._ledger.list_bookings(uid) if b["proposal_id"] == pid]
        return DD.invoice_body(pid, item, quote, customer, bookings, self._today())

    def reply(self, uid: str, pid: int) -> dict:
        item = self._item(uid, pid)
        quote = self.quote_for(uid, item)
        customer = self._customer(uid, item)
        draft = self._drafter.draft(DD.reply_prompt(item, quote, customer)).strip()
        if not draft:
            raise DocumentError(502, "회신 문안을 만들지 못했습니다. 다시 시도해 주세요.")
        return {"draft": draft}
