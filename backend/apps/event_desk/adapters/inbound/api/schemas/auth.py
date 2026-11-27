from typing import Callable
from fastapi import APIRouter, Header
from pydantic import BaseModel

class LoginIn(BaseModel):
    user_id: str
    password: str | None = None  # 손님과 운영자 모두 필수
