"""자원 라우트 5개: 장소와 장비 목록, 추가, 수정. 규칙은 application 서비스가 맡는다."""

from typing import Callable

from fastapi import APIRouter, Header
from pydantic import BaseModel

from apps.event_desk.app.use_cases.interactor.resources import EquipmentInput, VenueInput
from apps.event_desk.adapters.inbound.api.schemas.resources import VenueIn, EquipmentIn






def build_resources_router(*, service, get_session: Callable) -> APIRouter:
    router = APIRouter()

    def uid_of(token):
        return get_session(token).user_id

    @router.get("/api/resources")
    def resources(x_session_token: str | None = Header(default=None)):
        return service.list(uid_of(x_session_token))

    @router.post("/api/resources/venues")
    def venue_add(body: VenueIn, x_session_token: str | None = Header(default=None)):
        service.add_venue(uid_of(x_session_token), _venue(body))
        return {"ok": True}

    @router.put("/api/resources/venues/{name}")
    def venue_update(name: str, body: VenueIn, x_session_token: str | None = Header(default=None)):
        service.update_venue(uid_of(x_session_token), name, _venue(body))
        return {"ok": True}

    @router.post("/api/resources/equipment")
    def equipment_add(body: EquipmentIn, x_session_token: str | None = Header(default=None)):
        service.add_equipment(uid_of(x_session_token), _equipment(body))
        return {"ok": True}

    @router.put("/api/resources/equipment/{name}")
    def equipment_update(name: str, body: EquipmentIn, x_session_token: str | None = Header(default=None)):
        service.update_equipment(uid_of(x_session_token), name, _equipment(body))
        return {"ok": True}

    return router


def _venue(body: VenueIn) -> VenueInput:
    return VenueInput(name=body.name, capacity=body.capacity, booked_dates=list(body.booked_dates),
                      note=body.note, day_price=body.day_price)


def _equipment(body: EquipmentIn) -> EquipmentInput:
    return EquipmentInput(name=body.name, total=body.total, available=body.available, note=body.note,
                          unit_price=body.unit_price)
