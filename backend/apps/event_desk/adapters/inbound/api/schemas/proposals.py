from typing import Callable
from fastapi import APIRouter, Header, Response
from pydantic import BaseModel

class StatusIn(BaseModel):
    status: str

class AssigneeIn(BaseModel):
    assignee: str

class NoteIn(BaseModel):
    to_customer: bool = False  # 손님에게도 보이는 안내인지
    text: str

class CustomerLinkIn(BaseModel):
    customer_id: int | None = None

class DiscountIn(BaseModel):
    percent: float
