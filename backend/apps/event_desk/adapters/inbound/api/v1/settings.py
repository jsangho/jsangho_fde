"""설정과 데모 초기화 라우트 3개. 규칙은 application 서비스가 맡는다."""

from typing import Callable

from fastapi import APIRouter, Header
from pydantic import BaseModel
from apps.event_desk.adapters.inbound.api.schemas.settings import SettingsIn, DemoResetIn






def build_settings_router(*, service, get_session: Callable) -> APIRouter:
    router = APIRouter()

    @router.get("/api/settings")
    def settings_get(x_session_token: str | None = Header(default=None)):
        get_session(x_session_token)
        return service.get()

    @router.put("/api/settings")
    def settings_put(body: SettingsIn, x_session_token: str | None = Header(default=None)):
        get_session(x_session_token)
        return service.put(body.vat_percent)

    @router.post("/api/demo/reset")
    def demo_reset(body: DemoResetIn, x_session_token: str | None = Header(default=None)):
        """데모 데이터를 처음 상태로 되돌린다. 먼저 현재 DB와 자원 파일을 data/backup에 복사해 둔다."""
        get_session(x_session_token)
        return service.reset_demo(body.confirm)

    return router
