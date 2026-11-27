from typing import Callable
from fastapi import APIRouter, Header
from pydantic import BaseModel

class ChecklistIn(BaseModel):
    text: str
    owner: str = ""
    due: str = ""

class ChecklistPatch(BaseModel):
    done: bool | None = None
    owner: str | None = None
    due: str | None = None

class StaffIn(BaseModel):
    name: str
    role: str = ""
