"""대시보드와 보고서 라우트 2개. 계산은 application 서비스가 맡는다."""

from typing import Callable

from fastapi import APIRouter, Header, Response


def build_dashboard_router(*, service, get_session: Callable) -> APIRouter:
    router = APIRouter()

    @router.get("/api/dashboard")
    def dashboard(x_session_token: str | None = Header(default=None)):
        """요약 지표. 모든 값은 현재 저장된 제안, 예약, 할 일에서 계산한다."""
        return service.summary(get_session(x_session_token).user_id)

    @router.get("/api/report.xlsx")
    def report_xlsx(x_session_token: str | None = Header(default=None)):
        """전체 보고서: 제안 목록, 장소 예약, 장비 예약, 미완료 할 일."""
        return Response(
            content=service.report(get_session(x_session_token).user_id),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="report.xlsx"'},
        )

    return router
