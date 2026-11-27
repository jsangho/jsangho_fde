"""대시보드와 보고서 유스케이스. 모든 수치는 저장된 데이터에서 계산한다. 포트와 주입된 함수만 쓴다."""

import datetime
from typing import Callable

from apps.event_desk.domain.entities import dashboard as DB
from apps.event_desk.domain.entities import schedule as DS
from apps.event_desk.app.ports.outbound.repository import BookingLedger, CustomerBook, ProposalBook, ResourceBook, TaskStore


class DashboardService:
    def __init__(self, *, book: ProposalBook, ledger: BookingLedger, resources: ResourceBook, tasks: TaskStore,
                 customers: CustomerBook, quote_for: Callable[[str, dict], dict], report_xlsx: Callable,
                 today: Callable[[], datetime.date]):
        self._book = book
        self._ledger = ledger
        self._resources = resources
        self._tasks = tasks
        self._customers = customers
        self._quote_for = quote_for
        self._report_xlsx = report_xlsx
        self._today = today

    def summary(self, uid: str) -> dict:
        today = self._today()
        month = today.strftime("%Y-%m")
        today_iso = today.isoformat()
        rows = self._book.list_for_user(uid, None, None)
        confirmed = [r for r in rows if r["status"] == "확정"]
        expected = 0
        sample = False
        for r in confirmed:
            q = self._quote_for(uid, self._book.get_for_user(uid, r["id"]))
            expected += q["total"]
            sample = sample or q["sample_price"]
        bookings = self._ledger.list_bookings(uid)
        upcoming = [b for b in bookings if b["date"] >= today_iso]
        venues = self._resources.venues(uid)
        internal = []
        for v in venues.values():
            internal += [d for d in v.get("booked_dates", []) if d >= today_iso]
        tasks = self._tasks.open_tasks(uid)
        late = [t for t in tasks if t["due"] and t["due"] < today_iso]
        needs = 0
        for r in rows:
            if r["status"] in DS.QUEUE_EXCLUDED:
                continue
            if DS.queue_issues(self._book.get_for_user(uid, r["id"])["result"].get("checks") or []):
                needs += 1
        return {
            "month": month,
            "total": len(rows),
            "this_month": sum(1 for r in rows if datetime.datetime.fromtimestamp(r["created_at"]).strftime("%Y-%m") == month),
            "statuses": DB.status_counts(rows),
            "confirm_rate": DB.confirm_rate(rows),
            "needs_check": needs,
            "confirmed": len(confirmed),
            "expected_total": expected,
            "expected_is_sample": sample,
            "upcoming_bookings": len(upcoming),
            "internal_blocks": len(internal),
            "tasks_open": len(tasks),
            "tasks_late": len(late),
            "equipment": DB.equipment_load(self._ledger.list_equipment_bookings(uid), self._resources.equipment(uid), today_iso)[:6],
            "venues": [{"name": n, "booked_days": DB.booked_days(v.get("booked_dates", []), today_iso)} for n, v in venues.items()],
        }

    def report(self, uid: str) -> bytes:
        customers = {c["id"]: c["name"] for c in self._customers.list_customers(uid)}
        rows = []
        for p in self._book.list_for_user(uid, None, None):
            full = self._book.get_for_user(uid, p["id"])
            ext = full["result"].get("extraction") or {}
            rows.append({
                "id": p["id"], "status": p["status"], "label": p["label"], "assignee": p["assignee"],
                "customer": customers.get(full.get("customer_id")),
                "venue": ext.get("장소"), "schedule": ext.get("일정"), "message": p["message"],
                "created": datetime.datetime.fromtimestamp(p["created_at"]).strftime("%Y-%m-%d %H:%M"),
            })
        return self._report_xlsx(rows, self._ledger.list_bookings(uid), self._ledger.list_equipment_bookings(uid),
                                 self._tasks.open_tasks(uid))
