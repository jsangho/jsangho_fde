"""제출 규칙: 미가입 제안 한도, 주소별 시간당 한도, 메시지 길이, 제출 가능 상태.
외부 모듈을 import하지 않는다. 값만 받고 값만 돌려준다."""

GUEST_MAX_PROPOSALS = 5  # 미가입 계정 하나가 낼 수 있는 제안 수
GUEST_IP_MAX = 20  # 같은 주소에서 미가입 제안을 보낼 수 있는 수
GUEST_IP_WINDOW = 60 * 60  # 주소 한도를 세는 창(초)
MAX_MESSAGE_CHARS = 1000


def guest_limit_reached(count: int) -> bool:
    return count >= GUEST_MAX_PROPOSALS


def ip_limit_reached(hits: list[float], now: float) -> tuple[bool, list[float]]:
    """창 밖의 기록은 버린다. 한도에 찼으면 (True, 남은 기록)을, 아니면 now를 더한 기록과 함께 (False, 새 기록)을 돌려준다."""
    kept = [t for t in hits if now - t < GUEST_IP_WINDOW]
    if len(kept) >= GUEST_IP_MAX:
        return True, kept
    return False, kept + [now]


def message_too_long(text: str) -> bool:
    return len(text) > MAX_MESSAGE_CHARS


def submit_block_reason(status: str | None) -> str | None:
    """제출을 막는 이유 키. 허용이면 None."""
    if status in ("approved", "guest"):
        return None
    if status == "suspended":
        return "suspended"
    if status == "rejected":
        return "rejected"
    return "not_approved"
