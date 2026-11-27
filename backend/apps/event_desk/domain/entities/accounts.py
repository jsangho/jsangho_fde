"""손님 계정 규칙: 승인 결정, 사유, 알림 문구, 미가입 정리 기준, 비밀번호 길이.
외부 모듈을 import하지 않는다."""

DECISION_STATUS = {"approve": "approved", "reject": "rejected", "suspend": "suspended", "resume": "approved"}
CUSTOMER_STATUS = {"접수": "접수됨", "검토 중": "검토 중", "조건 확인 완료": "검토 중",
                   "확정": "확정", "보류": "보류", "반려": "반려"}  # 손님 화면에 보이는 상태 이름
NOTICE_LIMIT = 50  # 손님 계정에 남기는 알림 수(최근 것만)
GUEST_IDLE_DAYS = 180  # 이 기간 동안 쓰지 않은 미가입 계정은 정리 대상


def needs_reason(decision: str) -> bool:
    return decision == "reject"


def keeps_reason(decision: str) -> bool:
    """정지와 반려는 사유를 저장하고, 승인과 재개는 이전 사유를 지운다."""
    return decision in ("reject", "suspend")


def notice_text(decision: str, reason: str) -> str:
    return {
        "approve": "가입이 승인되었습니다. 이제 제안을 낼 수 있습니다.",
        "resume": "이용 정지가 풀렸습니다. 다시 제안을 낼 수 있습니다.",
        "reject": "가입이 반려되었습니다. 사유: " + reason,
        "suspend": "이용이 일시 정지되었습니다." + (" 사유: " + reason if reason else ""),
    }[decision]


def is_idle_guest(last_activity: float, created_at_ts: float, now: float) -> bool:
    """마지막 활동과 가입 시각 중 늦은 쪽이 기준 기간보다 오래됐으면 정리 대상이다. 정확히 경계면 남긴다."""
    cutoff = now - GUEST_IDLE_DAYS * 86400
    return max(last_activity, created_at_ts) < cutoff


def password_too_short(password: str, minimum: int) -> bool:
    return len(password) < minimum
