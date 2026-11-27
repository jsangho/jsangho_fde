"""운영 문서 라우트 5개: 견적, 견적 엑셀, 계약서, 청구서, 회신 문안. 규칙은 application 서비스가 맡는다."""

from typing import Callable

from fastapi import APIRouter, Header, Response


def build_documents_router(*, service, get_session: Callable) -> APIRouter:
    router = APIRouter()

    def uid_of(token):
        return get_session(token).user_id

    @router.get("/api/proposals/{proposal_id}/quote")
    def proposal_quote(proposal_id: int, x_session_token: str | None = Header(default=None)):
        return service.quote(uid_of(x_session_token), proposal_id)

    @router.get("/api/proposals/{proposal_id}/quote.xlsx")
    def proposal_quote_xlsx(proposal_id: int, x_session_token: str | None = Header(default=None)):
        return Response(
            content=service.quote_xlsx(uid_of(x_session_token), proposal_id),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="quote_{proposal_id}.xlsx"'},
        )

    @router.get("/api/proposals/{proposal_id}/contract")
    def proposal_contract(proposal_id: int, x_session_token: str | None = Header(default=None)):
        return service.contract(uid_of(x_session_token), proposal_id)

    @router.get("/api/proposals/{proposal_id}/invoice")
    def proposal_invoice(proposal_id: int, x_session_token: str | None = Header(default=None)):
        return service.invoice(uid_of(x_session_token), proposal_id)

    @router.post("/api/proposals/{proposal_id}/reply")
    def proposal_reply(proposal_id: int, x_session_token: str | None = Header(default=None)):
        return service.reply(uid_of(x_session_token), proposal_id)

    return router
