"""대화 세션 라우트 2개: 마지막 분석 결과 보기, 대화 초기화."""

from typing import Callable

from fastapi import APIRouter, Header


def build_session_state_router(*, get_session: Callable, session_view: Callable, last_analysis: Callable,
                               reset_conversation: Callable) -> APIRouter:
    router = APIRouter()

    @router.get("/api/analysis")
    def analysis(x_session_token: str | None = Header(default=None)):
        """마지막 턴의 분석 결과. 분석 페이지가 이 값을 읽는다."""
        return last_analysis(get_session(x_session_token))

    @router.post("/api/reset")
    def reset(x_session_token: str | None = Header(default=None)):
        sess = get_session(x_session_token)
        reset_conversation(sess)
        return session_view(sess)

    return router
