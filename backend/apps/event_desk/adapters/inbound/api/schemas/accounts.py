from typing import Callable
from fastapi import APIRouter, Header
from pydantic import BaseModel

class PasswordChangeIn(BaseModel):
    old_password: str
    new_password: str

class WithdrawIn(BaseModel):
    password: str

class ProfileIn(BaseModel):
    org_name: str
    contact_name: str
    contact_phone: str

class SignupIn(BaseModel):
    login_id: str
    password: str
    org_name: str
    contact_name: str
    contact_phone: str
