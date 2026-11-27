"""손님 계정 유스케이스: 비밀번호, 제안 조회와 취소, 알림, 정보 수정, 탈퇴, 가입, 승인, 재설정, 정리.
HTTP를 모르고, 포트만 부른다. 응답 문구와 처리 순서는 기존 app.py와 같다.
권한 확인(손님인지, 운영자인지)은 라우터가 한다."""

import datetime
from typing import Callable

from apps.event_desk.domain.entities import accounts as DA
from apps.event_desk.app.ports.outbound.repository import AccountBook, ProposalLinks, SessionTable


class AccountError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


class AccountService:
    def __init__(self, *, book: AccountBook, links: ProposalLinks, sessions: SessionTable,
                 hasher: Callable[[str], str], verifier: Callable[[str, str], bool],
                 validate_signup: Callable[[dict, set], tuple], new_customer_record: Callable[[dict, str], dict],
                 phone_ok: Callable[[str], bool], min_password: int,
                 now_iso: Callable[[], str], now_sec: Callable[[], str], now_ts: Callable[[], float]):
        self._book = book
        self._links = links
        self._sessions = sessions
        self._hash = hasher
        self._verify = verifier
        self._validate_signup = validate_signup
        self._new_record = new_customer_record
        self._phone_ok = phone_ok
        self._min = min_password
        self._now_iso = now_iso  # 알림 시각(분 단위)
        self._now_sec = now_sec  # 가입 시각(초 단위)
        self._now_ts = now_ts
        self._status_names = DA.CUSTOMER_STATUS

    # ---- 손님 본인 ----
    def change_password(self, uid: str, old: str, new: str, keep_token: str | None) -> None:
        rec = self._book.get(uid)
        if not self._verify(old, rec.get("password_hash", "")):
            raise AccountError(401, "현재 비밀번호가 맞지 않습니다.")
        if DA.password_too_short(new, self._min):
            raise AccountError(400, f"새 비밀번호는 {self._min}자 이상이어야 합니다.")
        self._book.set_fields(uid, {"password_hash": self._hash(new)})
        self._book.save()
        self._sessions.drop_user(uid, keep_token=keep_token)

    def list_proposals(self, customer_id: str) -> list:
        rows = self._links.list_for_customer(customer_id)
        return [{"id": r["id"], "title": r["message"][:80], "label": r["label"],
                 "status": self._status_names.get(r["status"], "검토 중"),
                 "created_at": r["created_at"], "updated_at": r["updated_at"]} for r in rows]

    def get_proposal(self, customer_id: str, proposal_id: int) -> dict:
        item = self._links.get_for_customer(customer_id, proposal_id)
        if item is None:
            raise AccountError(404, "제안을 찾을 수 없습니다.")
        ext = (item["result"].get("extraction") or {})
        keep = {k: ext[k] for k in ("장소", "일정", "인원", "예산", "장비목록") if ext.get(k) not in (None, "", [])}
        return {"id": item["id"], "title": item["message"][:200], "label": item["label"],
                "status": self._status_names.get(item["status"], "검토 중"), "created_at": item["created_at"],
                "updated_at": item["updated_at"], "extraction": keep,
                "notices": self._links.customer_notices(proposal_id)}

    def cancel_proposal(self, customer_id: str, proposal_id: int) -> None:
        outcome = self._links.cancel_for_customer(customer_id, proposal_id)
        if outcome == "not_found":
            raise AccountError(404, "제안을 찾을 수 없습니다.")
        if outcome == "not_cancelable":
            raise AccountError(400, "검토가 시작된 제안은 직접 취소할 수 없습니다. 운영자에게 연락해 주세요.")

    def mark_notices_read(self, uid: str) -> None:
        self._book.mark_notices_read(uid)
        self._book.save()

    def update_profile(self, uid: str, org: str, name: str, phone: str) -> None:
        rec = self._book.get(uid)
        if rec.get("kind") == "guest":
            raise AccountError(403, "미가입 계정은 저장된 정보가 없습니다. 가입하면 정보를 저장할 수 있습니다.")
        org, name, phone = org.strip(), name.strip(), phone.strip()
        if not org or len(org) > 60:
            raise AccountError(400, "주최사명을 입력해 주세요(60자 이하).")
        if not name or len(name) > 20:
            raise AccountError(400, "담당자 이름을 입력해 주세요(20자 이하).")
        if not self._phone_ok(phone):
            raise AccountError(400, "연락처는 010-1234-5678 형식으로 입력해 주세요.")
        self._book.set_fields(uid, {"org_name": org, "name": org, "contact_name": name, "contact_phone": phone})
        self._book.save()

    def withdraw(self, uid: str, password: str) -> None:
        rec = self._book.get(uid)
        if not self._verify(password, rec.get("password_hash", "")):
            raise AccountError(401, "비밀번호가 맞지 않습니다.")
        self._links.detach_owner(rec.get("customer_id", ""))
        self._book.remove(uid)
        self._book.save()
        self._sessions.drop_user(uid)

    # ---- 가입과 운영 처리 ----
    def signup(self, data: dict) -> dict:
        cleaned, errors = self._validate_signup(data, self._book.ids())
        if errors:
            raise AccountError(400, " ".join(errors))
        self._book.put(cleaned["login_id"], self._new_record(cleaned, self._now_sec()))
        self._book.save()
        return {"status": "pending", "message": "가입을 받았습니다. 운영자가 승인하면 로그인 후 제안을 낼 수 있습니다."}

    def pending_list(self) -> list:
        return [{"login_id": uid, "org_name": u.get("org_name"), "contact_name": u.get("contact_name"),
                 "contact_phone": u.get("contact_phone"), "created_at": u.get("created_at")}
                for uid, u in self._book.pending_customers()]

    def customer_account_list(self) -> list:
        rows = []
        for uid, u in self._book.customer_accounts():
            items = self._links.list_for_customer(u.get("customer_id", ""))
            rows.append({"login_id": uid, "org_name": u.get("org_name") or "", "contact_name": u.get("contact_name") or "",
                         "contact_phone": u.get("contact_phone") or "", "status": u.get("status", ""),
                         "proposal_count": len(items),
                         "last_at": max((i["updated_at"] for i in items), default=None)})
        rows.sort(key=lambda r: r["org_name"])
        return rows

    def decide(self, login_id: str, body: dict) -> dict:
        if self._book.role(login_id) != "customer" or (self._book.get(login_id) or {}).get("kind") == "guest":
            raise AccountError(404, "가입한 손님 계정이 아닙니다.")
        decision = body.get("decision")
        status = DA.DECISION_STATUS.get(decision)
        if not status:
            raise AccountError(400, "decision은 approve, reject, suspend, resume 중 하나여야 합니다.")
        reason = str(body.get("reason") or "").strip()[:300]
        if DA.needs_reason(decision) and not reason:
            raise AccountError(400, "반려할 때는 사유를 적어 주세요. 손님에게 보입니다.")
        self._book.set_fields(login_id, {"status": status,
                                         "decision_reason": reason if DA.keeps_reason(decision) else ""})
        self._book.add_notice(login_id, DA.notice_text(decision, reason), self._now_iso(), DA.NOTICE_LIMIT)
        self._book.save()
        return {"login_id": login_id, "status": status}

    def reset_password(self, login_id: str, new: str) -> None:
        if self._book.role(login_id) != "customer":
            raise AccountError(404, "손님 계정이 아닙니다.")
        if DA.password_too_short(new, self._min):
            raise AccountError(400, f"비밀번호는 {self._min}자 이상이어야 합니다.")
        self._book.set_fields(login_id, {"password_hash": self._hash(new)})
        self._book.save()
        self._sessions.drop_user(login_id)

    def purge_idle_guests(self) -> dict:
        now = self._now_ts()
        removed = 0
        for uid, rec in self._book.guest_accounts():
            last = self._links.last_activity(rec.get("customer_id", "")) or 0
            created = 0
            try:
                created = datetime.datetime.fromisoformat(rec.get("created_at", "")).timestamp()
            except ValueError:
                pass
            if DA.is_idle_guest(last, created, now):
                self._links.detach_owner(rec.get("customer_id", ""))
                self._book.remove(uid)
                self._sessions.drop_user(uid)
                removed += 1
        self._book.save()
        return {"removed": removed, "idle_days": DA.GUEST_IDLE_DAYS}
