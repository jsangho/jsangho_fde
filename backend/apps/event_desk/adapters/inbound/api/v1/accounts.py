"""손님 계정 라우트 13개(손님 본인 7, 가입과 운영 처리 5, 정리 1). 권한은 auth()로 확인하고, 규칙은 application 서비스가 맡는다."""

from typing import Callable

from fastapi import APIRouter, Header
from pydantic import BaseModel
from apps.event_desk.adapters.inbound.api.schemas.accounts import PasswordChangeIn, WithdrawIn, ProfileIn, SignupIn










def build_accounts_router(*, service, auth: Callable) -> APIRouter:
    router = APIRouter()

    # ---- 손님 본인 ----
    @router.post("/api/my/password")
    def my_password(body: PasswordChangeIn, x_session_token: str | None = Header(default=None)):
        """손님 본인의 비밀번호 변경. 이전 비밀번호가 맞아야 한다. 바꾸면 다른 기기의 로그인도 끊는다."""
        sess = auth(x_session_token, "customer")
        service.change_password(sess.user_id, body.old_password, body.new_password, x_session_token)
        return {"ok": True}

    @router.get("/api/my/proposals")
    def my_proposals(x_session_token: str | None = Header(default=None)):
        sess = auth(x_session_token, "customer")
        return {"proposals": service.list_proposals(sess.customer_id)}

    @router.get("/api/my/proposals/{proposal_id}")
    def my_proposal(proposal_id: int, x_session_token: str | None = Header(default=None)):
        sess = auth(x_session_token, "customer")
        return service.get_proposal(sess.customer_id, proposal_id)

    @router.post("/api/my/proposals/{proposal_id}/cancel")
    def my_cancel(proposal_id: int, x_session_token: str | None = Header(default=None)):
        sess = auth(x_session_token, "customer")
        service.cancel_proposal(sess.customer_id, proposal_id)
        return {"ok": True}

    @router.post("/api/my/notices/read")
    def my_notices_read(x_session_token: str | None = Header(default=None)):
        sess = auth(x_session_token, "customer")
        service.mark_notices_read(sess.user_id)
        return {"ok": True}

    @router.post("/api/my/profile")
    def my_profile(body: ProfileIn, x_session_token: str | None = Header(default=None)):
        """가입한 손님이 주최사명, 담당자, 연락처를 바꾼다. 미가입 계정은 정보를 저장하지 않으므로 쓸 수 없다."""
        sess = auth(x_session_token, "customer")
        service.update_profile(sess.user_id, body.org_name, body.contact_name, body.contact_phone)
        return {"ok": True}

    @router.post("/api/my/withdraw")
    def my_withdraw(body: WithdrawIn, x_session_token: str | None = Header(default=None)):
        """손님 탈퇴: 비밀번호를 확인한 뒤 계정을 지운다. 제안 기록은 남기고 주최사 연결만 끊는다."""
        sess = auth(x_session_token, "customer")
        service.withdraw(sess.user_id, body.password)
        return {"ok": True}

    # ---- 가입과 운영 처리 ----
    @router.post("/api/customer/signup")
    def customer_signup(body: SignupIn):
        """손님 가입. 계정은 승인 대기 상태로 만들고, 승인 전에는 제안을 낼 수 없다."""
        return service.signup(body.model_dump())

    @router.get("/api/customers/pending")
    def pending_customers(x_session_token: str | None = Header(default=None)):
        """운영자 전용: 승인 대기 손님 목록. 연락처는 운영자만 본다."""
        auth(x_session_token, "staff")
        return {"pending": service.pending_list()}

    @router.get("/api/customer-accounts")
    def customer_accounts(x_session_token: str | None = Header(default=None)):
        """운영자 전용: 가입한 손님 계정(주최사)과 각 주최사의 제안 수. 미가입 계정은 목록에 넣지 않는다."""
        auth(x_session_token, "staff")
        return {"items": service.customer_account_list()}

    @router.post("/api/customers/{login_id}/decision")
    def decide_customer(login_id: str, body: dict, x_session_token: str | None = Header(default=None)):
        """운영자 전용: 손님 계정을 승인하거나 반려한다. body = {"decision": "approve" | "reject"}."""
        auth(x_session_token, "staff")
        return service.decide(login_id, body)

    @router.post("/api/customers/{login_id}/reset-password")
    def staff_reset_password(login_id: str, body: PasswordChangeIn, x_session_token: str | None = Header(default=None)):
        """운영팀이 손님 비밀번호를 새로 정해 준다. 손님은 이 방법으로 되찾는다(이메일 발송 없이). 운영 계정은 여기서 바꾸지 않는다."""
        auth(x_session_token, "staff")
        service.reset_password(login_id, body.new_password)
        return {"ok": True}

    # ---- 정리 ----
    @router.post("/api/guests/purge")
    def purge_idle_guests(x_session_token: str | None = Header(default=None)):
        """운영팀 전용: 오랫동안 쓰지 않은 미가입 계정을 지운다. 제안 기록은 남기고 연결만 끊는다."""
        auth(x_session_token, "staff")
        return service.purge_idle_guests()

    return router
