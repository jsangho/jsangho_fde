"""저장소와 분석기 어댑터. 기존 모듈(USERS 딕셔너리, proposals_db, customer_auth, run_event_request)을 포트 모양으로 감싼다."""

import datetime
import threading
from typing import Callable

from apps.event_desk.adapters.outbound.repositories import customer_auth as CA
from apps.event_desk.adapters.outbound.repositories import proposals_db as PDB
from apps.event_desk.domain.entities import submission as D


class MemoryHitLog:
    """주소별 제출 시각을 메모리에 둔다. 서버를 다시 띄우면 비워진다. 확인과 기록은 한 번에 잠가 원자적으로 한다."""

    def __init__(self):
        self._hits: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def hit(self, ip: str, now: float) -> bool:
        with self._lock:
            blocked, kept = D.ip_limit_reached(self._hits.get(ip, []), now)
            self._hits[ip] = kept
            return blocked

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()


class MemoryQuotaGate:
    """미가입 계정별 제안 예약. 저장된 수 + 진행 중 예약이 한도에 닿으면 새 예약을 막는다.
    저장과 예약 반환을 한 잠금 안에서 해서, 저장된 수와 예약이 동시에 빠지거나 겹치지 않는다."""

    def __init__(self):
        self._reserved: dict[str, int] = {}
        self._lock = threading.Lock()

    def acquire(self, customer_id: str, saved_count: Callable[[], int], limit: int) -> bool:
        with self._lock:
            if saved_count() + self._reserved.get(customer_id, 0) >= limit:
                return False
            self._reserved[customer_id] = self._reserved.get(customer_id, 0) + 1
            return True

    def commit(self, customer_id: str, persist: Callable[[], object]) -> object:
        with self._lock:
            try:
                return persist()
            finally:
                self._drop(customer_id)

    def release(self, customer_id: str) -> None:
        with self._lock:
            self._drop(customer_id)

    def _drop(self, customer_id: str) -> None:
        left = self._reserved.get(customer_id, 0) - 1
        if left > 0:
            self._reserved[customer_id] = left
        else:
            self._reserved.pop(customer_id, None)


class JsonUserStore:
    def __init__(self, users: dict, save: Callable[[], None]):
        self._users = users
        self._save = save

    def get(self, user_id: str) -> dict | None:
        return self._users.get(user_id)

    def create_guest(self, login_id: str, password: str) -> dict:
        self._users[login_id] = CA.new_guest_record(login_id, password, datetime.datetime.now().isoformat(timespec="seconds"))
        self._save()
        return self._users[login_id]

    def password_ok(self, user_id: str, password: str) -> bool:
        return CA.verify_password(password, self._users[user_id].get("password_hash", ""))

    def is_locked(self, user_id: str) -> int:
        return CA.check_locked(user_id)

    def record_failure(self, user_id: str) -> None:
        CA.record_failure(user_id)

    def clear_failures(self, user_id: str) -> None:
        CA.clear_failures(user_id)


class SqlProposalStore:
    def __init__(self, pdb=PDB):
        self._pdb = pdb

    def create(self, pool_user_id: str, message: str, result: dict, owner_customer_id: str | None) -> int:
        return self._pdb.create(pool_user_id, message, result, owner_customer_id=owner_customer_id)

    def count_for_customer(self, customer_id: str) -> int:
        return len(self._pdb.list_for_customer(customer_id))

    def add_file_event(self, pool_user_id: str, proposal_id: int, filename: str, text_len: int) -> None:
        self._pdb.add_event(pool_user_id, proposal_id, "파일", f"{filename}에서 가져옴 · {text_len}자 사용")


class EventAnalyzer:
    """행사 제안 분석. actor.session이 있으면(채팅) 그 세션의 대화 기록을 쓰고, 없으면(미가입, 파일) 새 세션을 만든다."""

    def __init__(self, run_event_request: Callable, make_session: Callable[[str], object]):
        self._run = run_event_request
        self._make_session = make_session

    def analyze(self, actor, message: str, request_id: str) -> dict:
        session = actor.session if actor.session is not None else self._make_session(actor.user_id)
        return self._run(session, message, request_id)
