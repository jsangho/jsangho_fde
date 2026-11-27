"""고객(주최사) 관리 유스케이스: 목록, 추가, 상세, 수정. 저장소를 직접 부르지 않고 포트만 쓴다."""

from apps.event_desk.domain.entities import customers as DC
from apps.event_desk.app.ports.outbound.repository import CustomerBook


class CustomerError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


class CustomerService:
    def __init__(self, book: CustomerBook):
        self._book = book

    def list(self, uid: str) -> dict:
        return {"items": self._book.list_customers(uid)}

    def create(self, uid: str, name: str, contact: str, email: str, note: str) -> dict:
        try:
            cid = self._book.create_customer(uid, name, contact, email, note)
        except ValueError as e:
            raise CustomerError(DC.input_error_status(str(e)), str(e))
        return self._book.get_customer(uid, cid)

    def get(self, uid: str, customer_id: int) -> dict:
        item = self._book.get_customer(uid, customer_id)
        if item is None:
            raise CustomerError(404, "고객을 찾을 수 없습니다.")
        return item

    def update(self, uid: str, customer_id: int, name: str, contact: str, email: str, note: str) -> dict:
        try:
            ok = self._book.update_customer(uid, customer_id, name, contact, email, note)
        except ValueError as e:
            raise CustomerError(DC.input_error_status(str(e)), str(e))
        if not ok:
            raise CustomerError(404, "고객을 찾을 수 없습니다.")
        return self._book.get_customer(uid, customer_id)
