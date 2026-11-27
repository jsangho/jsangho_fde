"""로그인, 로그아웃, 내 정보 라우트 3개. 규칙은 application 서비스가 맡는다."""

from typing import Callable

from fastapi import APIRouter, Header
from pydantic import BaseModel
from apps.event_desk.adapters.inbound.api.schemas.auth import LoginIn




def build_auth_router(*, service, view: Callable) -> APIRouter:
    router = APIRouter()

    @router.post("/api/login")
    def login(body: LoginIn):
        """손님과 운영자 모두 비밀번호로 로그인한다. 없는 ID와 틀린 비밀번호는 같은 응답을 준다."""
        token, sess = service.login(body.user_id, body.password)
        return {"token": token, **view(sess)}

    @router.post("/api/logout")
    def logout(x_session_token: str | None = Header(default=None)):
        service.logout(x_session_token)
        return {"ok": True}

    @router.get("/api/me")
    def me(x_session_token: str | None = Header(default=None)):
        return view(service.session(x_session_token))

    return router
