"""자원 유스케이스: 장소와 장비 목록, 추가, 수정. HTTP와 파일을 모르고 포트만 부른다.
입력 검사 순서와 메시지는 기존 app.py와 같다."""

from dataclasses import dataclass

from apps.event_desk.domain.entities import resources as DR
from apps.event_desk.app.ports.outbound.repository import ResourceBook


class ResourceError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


@dataclass
class VenueInput:
    name: str | None
    capacity: int
    booked_dates: list[str]
    note: str
    day_price: int | None


@dataclass
class EquipmentInput:
    name: str | None
    total: int
    available: int
    note: str
    unit_price: int | None


class ResourceService:
    def __init__(self, book: ResourceBook):
        self._book = book

    def list(self, uid: str) -> dict:
        return {"venues": self._book.venues(uid), "equipment": self._book.equipment(uid)}

    def add_venue(self, uid: str, body: VenueInput) -> None:
        name = (body.name or "").strip()
        if not name:
            raise ResourceError(400, "장소 이름을 입력해 주세요.")
        if name in self._book.venues(uid):
            raise ResourceError(409, "이미 있는 장소 이름입니다.")
        self._check_venue(body)
        self._book.put_venue(uid, name, {"capacity": body.capacity, "booked_dates": sorted(set(_dates(body))),
                                         "note": body.note.strip(), "day_price": body.day_price, "price_is_sample": False})
        self._book.save()

    def update_venue(self, uid: str, name: str, body: VenueInput) -> None:
        if name not in self._book.venues(uid):
            raise ResourceError(404, "장소를 찾을 수 없습니다.")
        self._check_venue(body)
        old = self._book.venues(uid)[name]
        self._book.update_venue(uid, name, {
            "capacity": body.capacity, "booked_dates": sorted(set(_dates(body))), "note": body.note.strip(),
            "day_price": body.day_price,
            "price_is_sample": DR.keeps_sample(old.get("price_is_sample"), old.get("day_price"), body.day_price)})
        self._book.save()

    def add_equipment(self, uid: str, body: EquipmentInput) -> None:
        name = (body.name or "").strip()
        if not name:
            raise ResourceError(400, "장비 이름을 입력해 주세요.")
        if name in self._book.equipment(uid):
            raise ResourceError(409, "이미 있는 장비 이름입니다.")
        self._check_equipment(body)
        self._book.put_equipment(uid, name, {"total": body.total, "available": body.available, "note": body.note.strip(),
                                             "unit_price": body.unit_price, "price_is_sample": False})
        self._book.save()

    def update_equipment(self, uid: str, name: str, body: EquipmentInput) -> None:
        if name not in self._book.equipment(uid):
            raise ResourceError(404, "장비를 찾을 수 없습니다.")
        self._check_equipment(body)
        old = self._book.equipment(uid)[name]
        self._book.update_equipment(uid, name, {
            "total": body.total, "available": body.available, "note": body.note.strip(), "unit_price": body.unit_price,
            "price_is_sample": DR.keeps_sample(old.get("price_is_sample"), old.get("unit_price"), body.unit_price)})
        self._book.save()

    def _check_venue(self, body: VenueInput) -> None:
        msg = DR.venue_error(body.capacity, body.day_price, body.booked_dates)  # 원문을 넘겨 오류 문구의 날짜도 원문 그대로
        if msg:
            raise ResourceError(400, msg)

    def _check_equipment(self, body: EquipmentInput) -> None:
        msg = DR.equipment_error(body.total, body.available, body.unit_price)
        if msg:
            raise ResourceError(400, msg)


def _dates(body: VenueInput) -> list[str]:
    return [d.strip() for d in body.booked_dates]
