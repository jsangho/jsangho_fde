"""운영 제안 라우트 9개: 목록, 상세, 콜시트, 삭제, 손님 연결, 상태, 담당자, 메모, 할인. 규칙은 application 서비스가 맡는다."""

from typing import Callable

from fastapi import APIRouter, Header, Response
from pydantic import BaseModel
from apps.event_desk.adapters.inbound.api.schemas.proposals import StatusIn, AssigneeIn, NoteIn, CustomerLinkIn, DiscountIn












def build_proposals_router(*, service, get_session: Callable, clear_last_analysis: Callable) -> APIRouter:
    router = APIRouter()

    def uid_of(token):
        return get_session(token).user_id

    @router.get("/api/proposals")
    def proposals_list(status: str | None = None, q: str | None = None, label: str | None = None,
                       customer_id: int | None = None, x_session_token: str | None = Header(default=None)):
        return service.list(uid_of(x_session_token), status, q, label, customer_id)

    @router.get("/api/proposals/{proposal_id}")
    def proposal_detail(proposal_id: int, x_session_token: str | None = Header(default=None)):
        return service.detail(uid_of(x_session_token), proposal_id)

    @router.get("/api/proposals/{proposal_id}/callsheet")
    def proposal_callsheet(proposal_id: int, x_session_token: str | None = Header(default=None)):
        content = service.callsheet(uid_of(x_session_token), proposal_id)
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="callsheet_{proposal_id}.xlsx"'},
        )

    @router.delete("/api/proposals/{proposal_id}")
    def proposal_delete(proposal_id: int, x_session_token: str | None = Header(default=None)):
        sess = get_session(x_session_token)
        service.delete(sess.user_id, proposal_id)
        clear_last_analysis(sess, proposal_id)  # 마지막 분석 결과가 지운 제안이면 함께 비운다
        return {"ok": True}

    @router.post("/api/proposals/{proposal_id}/customer")
    def proposal_customer(proposal_id: int, body: CustomerLinkIn, x_session_token: str | None = Header(default=None)):
        return service.link_customer(uid_of(x_session_token), proposal_id, body.customer_id)

    @router.post("/api/proposals/{proposal_id}/status")
    def proposal_status(proposal_id: int, body: StatusIn, x_session_token: str | None = Header(default=None)):
        return service.set_status(uid_of(x_session_token), proposal_id, body.status)

    @router.post("/api/proposals/{proposal_id}/assignee")
    def proposal_assignee(proposal_id: int, body: AssigneeIn, x_session_token: str | None = Header(default=None)):
        return service.set_assignee(uid_of(x_session_token), proposal_id, body.assignee)

    @router.post("/api/proposals/{proposal_id}/notes")
    def proposal_note(proposal_id: int, body: NoteIn, x_session_token: str | None = Header(default=None)):
        return service.add_note(uid_of(x_session_token), proposal_id, body.text, body.to_customer)

    @router.post("/api/proposals/{proposal_id}/discount")
    def proposal_discount(proposal_id: int, body: DiscountIn, x_session_token: str | None = Header(default=None)):
        service.set_discount(uid_of(x_session_token), proposal_id, body.percent)
        return {"ok": True}

    return router
