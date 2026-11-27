"""일정과 검토 대기열 라우트 2개. 규칙은 application 서비스가 맡는다."""

from typing import Callable

from fastapi import APIRouter, Header


def build_schedule_router(*, service, get_session: Callable) -> APIRouter:
    router = APIRouter()

    @router.get("/api/calendar")
    def calendar_items(x_session_token: str | None = Header(default=None)):
        """일정 화면 데이터: 제안 목록(날짜, 장소, 장비 요청), 장소 정보, 장비 재고.
        날짜는 추출된 일정에서 읽고, 읽지 못하면 date가 null이다."""
        return service.calendar(get_session(x_session_token).user_id)

    @router.get("/api/queue")
    def review_queue(x_session_token: str | None = Header(default=None)):
        return service.queue(get_session(x_session_token).user_id)

    return router
