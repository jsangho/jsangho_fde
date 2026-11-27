"""고객(주최사) 관리 라우트 4개. 규칙은 application 서비스가 맡는다."""

from typing import Callable

from fastapi import APIRouter, Header
from pydantic import BaseModel
from apps.event_desk.adapters.inbound.api.schemas.customers import CustomerIn




def build_customers_router(*, service, get_session: Callable) -> APIRouter:
    router = APIRouter()

    def uid_of(token):
        return get_session(token).user_id

    @router.get("/api/customers")
    def customers_list(x_session_token: str | None = Header(default=None)):
        return service.list(uid_of(x_session_token))

    @router.post("/api/customers")
    def customers_create(body: CustomerIn, x_session_token: str | None = Header(default=None)):
        return service.create(uid_of(x_session_token), body.name, body.contact, body.email, body.note)

    @router.get("/api/customers/{customer_id}")
    def customers_get(customer_id: int, x_session_token: str | None = Header(default=None)):
        return service.get(uid_of(x_session_token), customer_id)

    @router.put("/api/customers/{customer_id}")
    def customers_update(customer_id: int, body: CustomerIn, x_session_token: str | None = Header(default=None)):
        return service.update(uid_of(x_session_token), customer_id, body.name, body.contact, body.email, body.note)

    return router
