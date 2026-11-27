"""대시보드와 보고서 규칙: 달·확정률·장비 정렬·기간 비교 같은 계산. 외부 모듈을 import하지 않는다."""

from apps.event_desk.domain.entities.proposals import STATUSES


def status_counts(rows: list[dict]) -> dict:
    statuses = {st: 0 for st in STATUSES}
    for r in rows:
        statuses[r["status"]] = statuses.get(r["status"], 0) + 1
    return statuses


def confirm_rate(rows: list[dict]) -> int:
    decided = [r for r in rows if r["status"] != "반려"]
    confirmed = [r for r in rows if r["status"] == "확정"]
    return round(len(confirmed) / len(decided) * 100) if decided else 0


def equipment_load(booked_rows: list[dict], available: dict, today_iso: str) -> list[dict]:
    """오늘 이후 확정 예약 수량을 장비별로 합치고, 많이 잡힌 순서로 정렬한다."""
    eq_booked: dict[str, int] = {}
    for e in booked_rows:
        if e["date"] >= today_iso:
            eq_booked[e["name"]] = eq_booked.get(e["name"], 0) + e["qty"]
    rows = [{"name": n, "booked": eq_booked.get(n, 0), "available": available[n]["available"]} for n in available]
    return sorted(rows, key=lambda x: -x["booked"])


def booked_days(dates: list[str], today_iso: str) -> int:
    return sum(1 for d in dates if d >= today_iso)
