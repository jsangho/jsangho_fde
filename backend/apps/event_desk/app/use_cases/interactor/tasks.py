"""할 일 유스케이스: 현장 체크리스트, 할 일 목록, 담당자 명단. HTTP와 저장소를 모르고 포트만 부른다.
오류 문구와 응답 형식은 기존 app.py와 같다."""

from apps.event_desk.domain.entities import tasks as DT
from apps.event_desk.app.ports.outbound.repository import BookingLedger, ProposalBook, TaskStore


class TaskError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


class TaskService:
    def __init__(self, *, book: ProposalBook, ledger: BookingLedger, store: TaskStore):
        self._book = book
        self._ledger = ledger
        self._store = store

    def _item(self, uid: str, pid: int) -> dict:
        item = self._book.get_for_user(uid, pid)
        if item is None:
            raise TaskError(404, "제안을 찾을 수 없습니다.")
        return item

    def checklist(self, uid: str, pid: int) -> dict:
        item = self._item(uid, pid)
        if item["status"] != "확정":
            return {"confirmed": False, "items": [], "staff": self._store.list_staff(uid)}
        schedule = (item["result"].get("extraction") or {}).get("일정", "")
        due = DT.event_due(self._ledger.list_bookings(uid), item["id"], schedule)
        self._store.ensure_default(uid, pid, due)
        return {"confirmed": True, "items": self._store.checklist_for(uid, pid), "staff": self._store.list_staff(uid)}

    def add_item(self, uid: str, pid: int, text: str, owner: str, due: str) -> dict:
        try:
            self._store.add_item(uid, pid, text, owner, due)
        except LookupError as e:
            raise TaskError(404, str(e))
        except ValueError as e:
            raise TaskError(400, str(e))
        return {"items": self._store.checklist_for(uid, pid)}

    def update_item(self, uid: str, item_id: int, done, owner, due) -> None:
        if not self._store.update_item(uid, item_id, done, owner, due):
            raise TaskError(404, "할 일을 찾을 수 없습니다.")

    def delete_item(self, uid: str, item_id: int) -> None:
        if not self._store.delete_item(uid, item_id):
            raise TaskError(404, "할 일을 찾을 수 없습니다.")

    def tasks(self, uid: str) -> dict:
        return {"items": self._store.open_tasks(uid), "staff": self._store.list_staff(uid)}

    def staff(self, uid: str) -> dict:
        return {"items": self._store.list_staff(uid)}

    def add_staff(self, uid: str, name: str, role: str) -> dict:
        try:
            self._store.add_staff(uid, name, role)
        except ValueError as e:
            raise TaskError(DT.staff_error_status(str(e)), str(e))
        return {"items": self._store.list_staff(uid)}

    def delete_staff(self, uid: str, staff_id: int) -> dict:
        if not self._store.delete_staff(uid, staff_id):
            raise TaskError(404, "담당자를 찾을 수 없습니다.")
        return {"items": self._store.list_staff(uid)}
