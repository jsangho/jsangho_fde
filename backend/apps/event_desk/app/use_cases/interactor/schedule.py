"""일정과 검토 대기열 유스케이스. HTTP를 모르고 포트만 부른다. 응답 형식은 기존 app.py와 같다."""

from apps.event_desk.domain.entities import schedule as DS
from apps.event_desk.app.ports.outbound.repository import BookingLedger, ProposalBook, ResourceBook


class ScheduleService:
    def __init__(self, *, book: ProposalBook, ledger: BookingLedger, resources: ResourceBook):
        self._book = book
        self._ledger = ledger
        self._resources = resources

    def calendar(self, uid: str) -> dict:
        registered = list(self._resources.equipment(uid).keys())
        items = []
        for row in self._book.list_for_user(uid, None, None):
            full = self._book.get_for_user(uid, row["id"])
            items.append(DS.calendar_item(row, full["result"].get("extraction") or {}, registered))
        return {
            "items": items,
            "venues": self._resources.venues(uid),
            "equipment": self._resources.equipment(uid),
            "bookings": self._ledger.list_bookings(uid),
            "equipment_bookings": self._ledger.list_equipment_bookings(uid),
        }

    def queue(self, uid: str) -> dict:
        items = []
        for row in self._book.list_for_user(uid, None, None):
            if row["status"] in DS.QUEUE_EXCLUDED:
                continue
            full = self._book.get_for_user(uid, row["id"])
            issues = DS.queue_issues((full["result"].get("checks") or []))
            if not issues:
                continue
            items.append({"id": row["id"], "message": row["message"][:80], "status": row["status"],
                          "label": row["label"] or "빈값", "issues": issues})
        items.sort(key=DS.queue_sort_key)
        return {"items": items}
