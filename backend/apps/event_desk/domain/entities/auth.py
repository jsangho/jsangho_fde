"""로그인과 세션 규칙: 역할 목록, 기본 역할, 세션 만료 시간, 권한 확인, 로그인 실패 문구.
외부 모듈을 import하지 않는다."""

ROLES = ("customer", "staff", "dev")
SESSION_IDLE_SECONDS = 8 * 60 * 60  # 이 시간 동안 쓰지 않으면 세션이 끝난다
BAD_LOGIN = "ID 또는 비밀번호가 맞지 않습니다."
NOT_SET = "비밀번호가 아직 설정되지 않은 계정입니다. 운영자가 설정해야 합니다."
NO_LOGIN = "로그인이 필요합니다."
EXPIRED = "오랫동안 쓰지 않아 로그아웃되었습니다. 다시 로그인해 주세요."
FORBIDDEN = "이 기능을 사용할 권한이 없습니다."


def role_of_record(rec: dict) -> str:
    """계정에 role이 없거나 알 수 없으면 운영자로 본다(기존 계정 호환)."""
    role = (rec or {}).get("role", "staff")
    return role if role in ROLES else "staff"


def is_expired(last_seen: float, now: float) -> bool:
    return now - last_seen > SESSION_IDLE_SECONDS


def role_allowed(role: str, allowed: tuple) -> bool:
    return role in allowed


def lock_minutes(wait_seconds: int) -> int:
    return wait_seconds // 60 + 1
