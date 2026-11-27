"""평가표 라우트 1개: 평가 보고서 조각(HTML). 운영자 전용이라 운영 계정 세션이 있어야 한다. 화면은 frontend/의 평가표 페이지가 이 값을 불러 그린다."""

from fastapi import APIRouter, Header
from fastapi.responses import HTMLResponse


def build_evaluation_router(*, service, auth) -> APIRouter:
    router = APIRouter()

    @router.get("/api/evaluation/report")
    def evaluation_report(x_session_token: str | None = Header(default=None)):
        auth(x_session_token, "staff")
        return HTMLResponse(service.fragment())

    return router
