from typing import Callable
from fastapi import APIRouter, Header
from pydantic import BaseModel

class SettingsIn(BaseModel):
    vat_percent: float

class DemoResetIn(BaseModel):
    confirm: str
