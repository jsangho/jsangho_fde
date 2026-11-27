"""자원 규칙: 장소와 장비 입력 검사, 수정 뒤 예시 단가 표시 여부.
외부 모듈을 import하지 않는다(날짜 검사는 표준 라이브러리만 쓴다)."""

import datetime


def valid_date(d: str) -> bool:
    try:
        datetime.date.fromisoformat(d)
    except ValueError:
        return False
    return True


def venue_error(capacity: int, day_price, booked_dates: list[str]) -> str | None:
    """장소 입력 오류 메시지. 검사 순서: 대관료, 수용 인원, 날짜 형식."""
    if day_price is not None and day_price < 0:
        return "대관료는 0 이상이어야 합니다."
    if capacity <= 0:
        return "수용 인원은 1명 이상이어야 합니다."
    bad = [d for d in booked_dates if not valid_date(d.strip())]
    if bad:
        return f"날짜 형식이 맞지 않습니다: {', '.join(bad)} (예: 2026-12-05)"
    return None


def equipment_error(total: int, available: int, unit_price) -> str | None:
    """장비 입력 오류 메시지. 검사 순서: 대여료, 수량 음수, 사용 가능 수량 초과."""
    if unit_price is not None and unit_price < 0:
        return "대여료는 0 이상이어야 합니다."
    if total < 0 or available < 0:
        return "수량은 0 이상이어야 합니다."
    if available > total:
        return "사용 가능 수량은 보유 수량을 넘을 수 없습니다."
    return None


def keeps_sample(old_is_sample, old_price, new_price) -> bool:
    """단가가 바뀌지 않았을 때만 예시 단가 표시를 유지한다. 바뀌면 실제 입력값으로 본다."""
    return bool(old_is_sample) and old_price == new_price
