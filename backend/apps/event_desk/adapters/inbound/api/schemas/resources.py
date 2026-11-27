from typing import Callable
from fastapi import APIRouter, Header
from pydantic import BaseModel
from apps.event_desk.app.use_cases.interactor.resources import EquipmentInput, VenueInput

class VenueIn(BaseModel):
    name: str | None = None
    capacity: int
    booked_dates: list[str] = []
    note: str = ""
    day_price: int | None = None  # 대관료(원/일). 비우면 견적에서 '단가 없음'으로 표시한다.

class EquipmentIn(BaseModel):
    name: str | None = None
    total: int
    available: int
    note: str = ""
    unit_price: int | None = None  # 대여료(원/개/일). 비우면 견적에서 '단가 없음'으로 표시한다.
