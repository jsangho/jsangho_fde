"""제출 유스케이스: 미가입 제안, 손님 파일 제안, 손님 행사 채팅.
HTTP, 저장소, LLM을 직접 부르지 않는다. 포트(ports.py)만 호출한다.
미가입 계정의 제안 수는 분석 전에 예약하고(QuotaGate), 저장이 끝나면 예약을 돌려준다.
분석이 실패하면 예약만 돌려주고 제안은 저장하지 않는다. 주소 한도는 확인 순간에 한 번 센다(실패한 요청도 센다, 기존 동작)."""

import time
import uuid
from dataclasses import dataclass
from typing import Callable

from apps.event_desk.domain.entities import submission as D
from apps.event_desk.app.ports.outbound.repository import Analyzer, HitLog, ProposalStore, QuotaGate, UserStore

ROLE_CUSTOMER = "customer"
ACCOUNT_LIMIT_MSG = "이 ID로 낼 수 있는 제안 수를 넘었습니다."
IP_LIMIT_MSG = "잠시 후 다시 시도해 주세요. 한 시간에 보낼 수 있는 미가입 제안 수를 넘었습니다."
GUEST_MESSAGE = ("접수번호 {pid}번으로 접수했습니다. 진행 상태는 같은 ID와 비밀번호로 로그인하면 볼 수 있습니다. "
                 "연락처는 제안 내용에 적힌 것만 운영팀이 볼 수 있습니다.")
BLOCK_MESSAGES = {
    "suspended": "이용이 일시 정지되었습니다. 운영팀에 연락해 주세요.",
    "rejected": "가입이 반려되어 제안을 낼 수 없습니다. 반려 사유는 화면에서 확인해 주세요.",
    "not_approved": "승인 후 제안을 낼 수 있습니다. 승인 대기 중이면 운영자가 확인할 때까지 기다려 주세요.",
}


class SubmissionError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


@dataclass
class Actor:
    """제출하는 사람의 값. session은 대화 기록을 가진 세션 객체를 담는 불투명한 손잡이다(분석기 어댑터만 읽는다)."""
    user_id: str
    role: str
    customer_id: str | None
    status: str | None
    pool_user_id: str
    session: object | None = None
    ip: str = "unknown"  # 미가입 주소 한도를 셀 때 쓴다


def customer_view(result: dict, customer_reply: str) -> dict:
    """손님에게 돌려줄 응답: 분류, 손님이 낸 내용의 추출 요약, 접수 안내만 남긴다."""
    ext = result.get("extraction") or {}
    keep = {k: ext[k] for k in ("장소", "일정", "인원", "예산", "장비목록") if ext.get(k) not in (None, "", [])}
    return {"proposal_id": result.get("proposal_id"), "label": result.get("label"),
            "extraction": keep, "reply": customer_reply, "status": "접수됨"}


class SubmissionService:
    def __init__(self, users: UserStore, proposals: ProposalStore, hits: HitLog, quota: QuotaGate,
                 analyzer: Analyzer, customer_reply: Callable[[], str], login_id_ok: Callable[[str], bool],
                 min_password: int, agency_pool_id: str, clock: Callable[[], float] = time.time):
        self._users = users
        self._proposals = proposals
        self._hits = hits
        self._quota = quota
        self._analyzer = analyzer
        self._reply = customer_reply  # 호출 시점에 읽는다
        self._login_id_ok = login_id_ok
        self._min_password = min_password
        self._pool = agency_pool_id
        self._clock = clock

    # ---- 공통 규칙 ----
    def _reserve_guest(self, customer_id: str) -> None:
        if not self._quota.acquire(customer_id, lambda: self._proposals.count_for_customer(customer_id),
                                   D.GUEST_MAX_PROPOSALS):
            raise SubmissionError(429, ACCOUNT_LIMIT_MSG)

    def _admit(self, actor: Actor) -> bool:
        """제출 전 확인. 손님이면 상태를 보고, 미가입이면 계정 한도를 예약하고 주소 한도를 센다.
        돌려주는 값은 예약했는지 여부다(예약했으면 호출한 쪽이 commit 또는 release 해야 한다)."""
        if actor.role != ROLE_CUSTOMER:
            return False
        reason = D.submit_block_reason(actor.status)
        if reason:
            raise SubmissionError(403, BLOCK_MESSAGES[reason])
        if actor.status != "guest":
            return False
        self._reserve_guest(actor.customer_id)
        if self._hits.hit(actor.ip, self._clock()):
            self._quota.release(actor.customer_id)
            raise SubmissionError(429, IP_LIMIT_MSG)
        return True

    def _run(self, actor: Actor, reserved: bool, message: str, request_id: str,
             persist: Callable[[dict], object]) -> object:
        """분석하고 저장한다. 예약이 있으면 저장 과정을 예약 게이트 안에서 돌리고, 실패하면 예약을 돌려준다."""
        if not reserved:
            return persist(self._analyzer.analyze(actor, message, request_id))
        try:
            result = self._analyzer.analyze(actor, message, request_id)
        except BaseException:
            self._quota.release(actor.customer_id)
            raise
        return self._quota.commit(actor.customer_id, lambda: persist(result))

    def _check_message(self, text: str) -> str:
        message = text.strip()
        if not message:
            raise SubmissionError(400, "메시지를 입력해 주세요.")
        if D.message_too_long(message):
            raise SubmissionError(400, f"메시지는 {D.MAX_MESSAGE_CHARS}자 이하로 입력해 주세요.")
        return message

    # ---- 유스케이스 ----
    def submit_guest(self, login_id: str, password: str, message: str, ip: str) -> dict:
        if self._hits.hit(ip, self._clock()):
            raise SubmissionError(429, IP_LIMIT_MSG)
        lid = login_id.strip().lower()
        text = message.strip()
        if not text:
            raise SubmissionError(400, "제안 내용을 입력해 주세요.")
        if D.message_too_long(text):
            raise SubmissionError(400, f"제안 내용은 {D.MAX_MESSAGE_CHARS}자 이하로 입력해 주세요.")
        if not self._login_id_ok(lid):
            raise SubmissionError(400, "로그인 ID는 영문, 숫자, 한글, 밑줄(_), 하이픈(-)으로 2~20자여야 합니다. 띄어쓰기는 쓸 수 없습니다.")
        if len(password) < self._min_password:
            raise SubmissionError(400, f"비밀번호는 {self._min_password}자 이상이어야 합니다.")
        existing = self._users.get(lid)
        if existing is not None:
            if existing.get("role") != ROLE_CUSTOMER or existing.get("kind") != "guest":
                raise SubmissionError(409, "이미 가입한 ID이거나 사용할 수 없는 ID입니다. 로그인해 주세요.")
            wait = self._users.is_locked(lid)
            if wait:
                raise SubmissionError(429, f"로그인 실패가 많아 {wait // 60 + 1}분 뒤에 다시 시도해 주세요.")
            if not self._users.password_ok(lid, password):
                self._users.record_failure(lid)
                raise SubmissionError(401, "ID 또는 비밀번호가 맞지 않습니다.")
            self._users.clear_failures(lid)
            cust_id = existing["customer_id"]
        else:
            cust_id = self._users.create_guest(lid, password)["customer_id"]
        self._reserve_guest(cust_id)
        actor = Actor(user_id=lid, role=ROLE_CUSTOMER, customer_id=cust_id, status="guest", pool_user_id=self._pool)

        def persist(result: dict) -> dict:
            pid = self._proposals.create(self._pool, text, result, cust_id)
            return {"proposal_id": pid, "login_id": lid, "status": "접수됨",
                    "message": GUEST_MESSAGE.format(pid=pid), "reply": self._reply()}

        return self._run(actor, True, text, _request_id(), persist)

    def submit_file(self, actor: Actor, filename: str, data: bytes, extract: Callable[[str, bytes], str]) -> dict:
        reserved = self._admit(actor)
        try:
            text = extract(filename, data)
        except BaseException as e:
            if reserved:
                self._quota.release(actor.customer_id)
            if isinstance(e, ValueError):
                raise SubmissionError(400, str(e))
            raise

        def persist(result: dict) -> dict:
            result["proposal_id"] = self._proposals.create(actor.pool_user_id, text, result, actor.customer_id)
            self._proposals.add_file_event(actor.pool_user_id, result["proposal_id"], filename, len(text))
            result["source_file"] = filename
            return result

        return self._run(actor, reserved, text, _request_id(), persist)

    def submit_event_chat(self, actor: Actor, message: str, request_id: str) -> dict:
        reserved = self._admit(actor)
        try:
            text = self._check_message(message)
        except BaseException:
            if reserved:
                self._quota.release(actor.customer_id)
            raise

        def persist(result: dict) -> dict:
            result["proposal_id"] = self._proposals.create(actor.pool_user_id, text, result, actor.customer_id)
            return result

        return self._run(actor, reserved, text, request_id, persist)


def _request_id() -> str:
    return uuid.uuid4().hex[:12]
