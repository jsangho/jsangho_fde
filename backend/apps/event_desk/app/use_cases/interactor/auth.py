"""로그인, 로그아웃, 세션 확인 유스케이스. 저장소와 비밀번호 검사는 포트로 부른다."""

import time
from typing import Callable

from apps.event_desk.domain.entities import auth as DA
from apps.event_desk.app.ports.outbound.repository import AccountBook, LoginGuard, SessionRegistry


class AuthError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


class AuthService:
    def __init__(self, *, book: AccountBook, guard: LoginGuard, registry: SessionRegistry,
                 verify: Callable[[str, str], bool], clock: Callable[[], float] = time.time):
        self._book = book
        self._guard = guard
        self._registry = registry
        self._verify = verify
        self._clock = clock

    def login(self, raw_user_id: str, password: str | None) -> tuple[str, object]:
        user_id = raw_user_id.strip()
        rec = self._book.get(user_id)
        if rec is None:
            raise AuthError(401, DA.BAD_LOGIN)
        wait = self._guard.is_locked(user_id)
        if wait:
            raise AuthError(429, f"로그인 실패가 많아 {DA.lock_minutes(wait)}분 뒤에 다시 시도해 주세요.")
        stored = rec.get("password_hash", "")
        if not stored:
            raise AuthError(409, DA.NOT_SET)
        if not password or not self._verify(password, stored):
            self._guard.record_failure(user_id)
            raise AuthError(401, DA.BAD_LOGIN)
        self._guard.clear_failures(user_id)
        return self._registry.create(user_id)

    def logout(self, token: str | None) -> None:
        self._registry.drop(token or "")
        self._registry.save()

    def session(self, token: str | None):
        """요청마다 쓰는 세션 확인: 없으면 401, 오래 쓰지 않았으면 끊고 401, 아니면 마지막 사용 시각을 갱신한다."""
        if not token:
            raise AuthError(401, DA.NO_LOGIN)
        sess = self._registry.get(token)
        if sess is None:
            raise AuthError(401, DA.NO_LOGIN)
        now = self._clock()
        if DA.is_expired(sess.last_seen, now):
            self._registry.drop(token)
            self._registry.save()
            raise AuthError(401, DA.EXPIRED)
        sess.last_seen = now
        return sess

    def require(self, token: str | None, *roles: str):
        sess = self.session(token)
        if roles and not DA.role_allowed(self._book.role(sess.user_id), roles):
            raise AuthError(403, DA.FORBIDDEN)
        return sess

    def customer_session(self, token: str | None):
        """손님 보호 미들웨어용: 세션을 갱신하지 않고, 손님 세션이면 돌려준다."""
        sess = self._registry.get(token or "")
        if sess is not None and self._book.role(sess.user_id) == "customer":
            return sess
        return None
