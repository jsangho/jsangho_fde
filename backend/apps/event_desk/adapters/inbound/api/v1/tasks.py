"""할 일 라우트 8개: 현장 체크리스트 4, 할 일 목록 1, 담당자 3. 규칙은 application 서비스가 맡는다."""

from typing import Callable

from fastapi import APIRouter, Header
from pydantic import BaseModel
from apps.event_desk.adapters.inbound.api.schemas.tasks import ChecklistIn, ChecklistPatch, StaffIn








def build_tasks_router(*, service, get_session: Callable) -> APIRouter:
    router = APIRouter()

    def uid_of(token):
        return get_session(token).user_id

    @router.get("/api/proposals/{proposal_id}/checklist")
    def proposal_checklist(proposal_id: int, x_session_token: str | None = Header(default=None)):
        return service.checklist(uid_of(x_session_token), proposal_id)

    @router.post("/api/proposals/{proposal_id}/checklist")
    def proposal_checklist_add(proposal_id: int, body: ChecklistIn, x_session_token: str | None = Header(default=None)):
        return service.add_item(uid_of(x_session_token), proposal_id, body.text, body.owner, body.due)

    @router.put("/api/checklist/{item_id}")
    def checklist_update(item_id: int, body: ChecklistPatch, x_session_token: str | None = Header(default=None)):
        service.update_item(uid_of(x_session_token), item_id, body.done, body.owner, body.due)
        return {"ok": True}

    @router.delete("/api/checklist/{item_id}")
    def checklist_delete(item_id: int, x_session_token: str | None = Header(default=None)):
        service.delete_item(uid_of(x_session_token), item_id)
        return {"ok": True}

    @router.get("/api/tasks")
    def tasks_list(x_session_token: str | None = Header(default=None)):
        return service.tasks(uid_of(x_session_token))

    @router.get("/api/staff")
    def staff_list(x_session_token: str | None = Header(default=None)):
        return service.staff(uid_of(x_session_token))

    @router.post("/api/staff")
    def staff_add(body: StaffIn, x_session_token: str | None = Header(default=None)):
        return service.add_staff(uid_of(x_session_token), body.name, body.role)

    @router.delete("/api/staff/{staff_id}")
    def staff_delete(staff_id: int, x_session_token: str | None = Header(default=None)):
        return service.delete_staff(uid_of(x_session_token), staff_id)

    return router
