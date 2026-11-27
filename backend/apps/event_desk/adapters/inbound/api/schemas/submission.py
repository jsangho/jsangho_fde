from typing import Callable
from urllib.parse import unquote
from fastapi import APIRouter, Header, Request
from pydantic import BaseModel

class GuestProposalIn(BaseModel):
    login_id: str
    password: str
    message: str
