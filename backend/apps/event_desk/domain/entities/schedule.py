"""일정과 검토 대기열 규칙: 대기열에서 빼는 상태, 검사 결과 중 대기열에 올리는 항목, 정렬, 일정 항목의 모양.
외부 모듈을 import하지 않는다(domain.proposals만 쓴다)."""

from apps.event_desk.domain.entities.proposals import parse_equipment_requests, parse_event_date

QUEUE_EXCLUDED = ("확정", "반려")  # 대기열에서 빼는 상태(이미 끝난 제안)
ISSUE_KINDS = ("위반", "부족")


def queue_issues(checks: list) -> list:
    return [c for c in (checks or []) if c.get("구분") in ISSUE_KINDS]


def queue_sort_key(item: dict):
    """위반이 있는 제안을 먼저, 그다음 제안 번호순."""
    return (not any(i["구분"] == "위반" for i in item["issues"]), item["id"])


def calendar_item(row: dict, extraction: dict, registered: list[str]) -> dict:
    return {
        "id": row["id"],
        "message": row["message"][:80],
        "label": row["label"] or "빈값",
        "status": row["status"],
        "assignee": row["assignee"],
        "venue": extraction.get("장소") or "없음",
        "schedule_text": extraction.get("일정") or "",
        "date": parse_event_date(extraction.get("일정", "")),
        "equipment": parse_equipment_requests(extraction, registered),
    }
