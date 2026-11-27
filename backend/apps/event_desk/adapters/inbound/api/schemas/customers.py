from typing import Callable
from fastapi import APIRouter, Header
from pydantic import BaseModel

class CustomerIn(BaseModel):
    name: str
    contact: str = ""
    email: str = ""
    note: str = ""
