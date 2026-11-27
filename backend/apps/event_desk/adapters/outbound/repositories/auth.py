"""로그인 실패 기록과 세션 표 어댑터. 세션 객체와 저장 파일 경로는 app의 것을 호출 시점에 찾는다."""

import json
import uuid
from typing import Callable

from apps.event_desk.adapters.outbound.repositories import customer_auth as CA


class CustomerLoginGuard:
    def is_locked(self, uid):
        return CA.check_locked(uid)

    def record_failure(self, uid):
        CA.record_failure(uid)

    def clear_failures(self, uid):
        CA.clear_failures(uid)


class SessionRegistryAdapter:
    """로그인 토큰을 세션 사전에 두고, 토큰과 사용자 ID만 파일에 남긴다(서버를 다시 띄워도 로그인이 유지되도록)."""

    def __init__(self, sessions: dict, file_path: Callable, new_session: Callable[[str], object],
                 known_user: Callable[[str], bool]):
        self._sessions = sessions
        self._file = file_path
        self._new = new_session
        self._known = known_user

    def load(self):
        f = self._file()
        if not f.exists():
            return
        try:
            saved = json.loads(f.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            return
        for token, user_id in saved.items():
            if self._known(user_id):
                self._sessions[token] = self._new(user_id)

    def create(self, uid):
        token = uuid.uuid4().hex
        self._sessions[token] = self._new(uid)
        self.save()
        return token, self._sessions[token]

    def get(self, token):
        return self._sessions.get(token)

    def drop(self, token):
        self._sessions.pop(token, None)

    def save(self):
        self._file().write_text(json.dumps({t: s.user_id for t, s in self._sessions.items()}, ensure_ascii=False),
                                encoding="utf-8")
