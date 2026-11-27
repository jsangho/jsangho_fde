"""고객(주최사) 관리 규칙: 입력 오류의 상태 코드.
외부 모듈을 import하지 않는다."""


def input_error_status(message: str) -> int:
    """입력이 비었으면 400, 이름이 겹치는 등 충돌이면 409."""
    return 400 if "입력" in message else 409
