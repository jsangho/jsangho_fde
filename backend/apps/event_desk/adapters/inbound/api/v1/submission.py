"""제출 경로의 HTTP 라우트: 미가입 제안, 손님 파일 제안. 규칙은 application 서비스가 맡고, 여기는 요청과 응답만 옮긴다."""

from typing import Callable
from urllib.parse import unquote

from fastapi import APIRouter, Header, Request
from pydantic import BaseModel
from apps.event_desk.adapters.inbound.api.schemas.submission import GuestProposalIn




def build_router(*, service, get_session: Callable, actor_of: Callable, extract_text: Callable,
                 customer_view: Callable, is_customer: Callable) -> APIRouter:
    router = APIRouter()

    @router.post("/api/guest/proposal")
    def guest_proposal(body: GuestProposalIn, request: Request):
        """미가입 제안: 가입 정보를 저장하지 않고 제안을 낸다. ID와 비밀번호만 정하고, 같은 ID와 비밀번호로 다시 들어와 본다."""
        ip = request.client.host if request.client else "unknown"
        return service.submit_guest(body.login_id, body.password, body.message, ip)

    @router.post("/api/proposals/upload")
    async def proposal_upload(request: Request, x_session_token: str | None = Header(default=None),
                              x_filename: str | None = Header(default=None)):
        """제안서 파일(txt, md, csv, xlsx, pdf)을 읽어 행사 제안으로 보낸다. 본문은 파일 바이트 그대로다."""
        sess = get_session(x_session_token)
        filename = unquote(x_filename or "제안서")
        data = await request.body()
        result = service.submit_file(actor_of(sess, request), filename, data, extract_text)
        sess.last_analysis = result
        return customer_view(result) if is_customer(sess) else result

    return router
