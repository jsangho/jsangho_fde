"""할 일 규칙: 기본 체크리스트의 기한(행사 날짜), 담당자 입력 오류의 상태 코드.
외부 모듈을 import하지 않는다(날짜 읽기는 domain.proposals를 쓴다)."""

from apps.event_desk.domain.entities.proposals import parse_event_date


def event_due(bookings: list, proposal_id: int, schedule_text: str) -> str:
    """기한 기본값: 확정 예약 날짜, 없으면 추출된 일정 날짜."""
    for b in bookings:
        if b["proposal_id"] == proposal_id:
            return b["date"]
    return parse_event_date(schedule_text or "") or ""


def staff_error_status(message: str) -> int:
    """담당자 추가 오류: 입력이 비었으면 400, 같은 이름이 이미 있으면 409."""
    return 400 if "입력" in message else 409
