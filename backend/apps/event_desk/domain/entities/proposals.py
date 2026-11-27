"""운영 제안 규칙: 상태 목록, 날짜와 장비 읽기, 이름 찾기, 확정 계획, 출처 이름.
외부 모듈을 import하지 않는다. 값만 받고 값만 돌려준다."""

import re
from dataclasses import dataclass, field

STATUSES = ["접수", "검토 중", "조건 확인 완료", "확정", "보류", "반려"]


def parse_event_date(text: str) -> str | None:
    """'12월 5일' 또는 '2026-12-05'를 YYYY-MM-DD로 바꾼다. 연도가 없으면 2026년으로 본다. 날짜가 없으면 None."""
    m = re.search(r"(20\d\d)-(\d{1,2})-(\d{1,2})", text or "")
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    m = re.search(r"(\d{1,2})\s*월\s*(\d{1,2})\s*일", text or "")
    if m:
        return f"2026-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
    return None


def find_key(table, query: str) -> str | None:
    """정확히 일치하거나 공백을 무시하고 서로 포함하는 이름을 찾는다. table은 이름들(또는 이름을 키로 가진 dict)이다."""
    q = str(query).replace(" ", "").lower()
    for key in table:
        k = key.replace(" ", "").lower()
        if q == k or q in k or k in q:
            return key
    return None


def parse_equipment_requests(ext: dict, registered: list[str]) -> list[dict]:
    """추출된 장비 목록을 등록된 장비 이름과 수량으로 바꾼다. 등록되지 않은 항목은 name을 None으로 둔다."""
    raw_items = ext.get("장비목록") or []
    if not raw_items and ext.get("장비") and ext["장비"] != "없음":
        raw_items = [x.strip() for x in ext["장비"].split(",") if x.strip()]
    out = []
    for raw in raw_items:
        name = next((k for k in sorted(registered, key=len, reverse=True) if k in raw), None)
        m = re.search(r"(\d+)", raw)
        qty = int(m.group(1)) if m else 1
        out.append({"name": name, "qty": qty, "raw": raw})
    return out


@dataclass
class Rejection:
    status: int
    detail: str


@dataclass
class ConfirmPlan:
    venue: str
    need: dict = field(default_factory=dict)  # 장비 이름 -> 수량


def plan_confirmation(ext: dict, date: str | None, venues: dict, equipment: dict, reserved: dict):
    """확정 계획. 거절이면 Rejection, 가능하면 ConfirmPlan을 돌려준다.
    venues: 장소 이름 -> 내부 예약 날짜 목록. equipment: 장비 이름 -> 사용 가능 수량.
    reserved: 장비 이름 -> 이 날짜에 다른 확정 제안이 잡은 수량(이 제안 자신은 뺀 값)."""
    venue_text = ext.get("장소") or "없음"
    if venue_text == "없음" or not date:
        return Rejection(400, "장소와 날짜가 있어야 확정할 수 있습니다. 제안 내용을 확인해 주세요.")
    venue = find_key(venues, venue_text)
    if venue is None:
        return Rejection(400, f"등록되지 않은 장소({venue_text})라서 예약할 수 없습니다.")
    if date in venues[venue]:
        return Rejection(409, f"{venue} {date}은(는) 기존 예약으로 이미 막혀 있습니다.")
    need: dict[str, int] = {}
    for r in parse_equipment_requests(ext, list(equipment.keys())):
        if r["name"]:
            need[r["name"]] = need.get(r["name"], 0) + r["qty"]
    for name, qty in need.items():
        remaining = equipment[name] - reserved.get(name, 0)
        if qty > remaining:
            return Rejection(409, f"{name} {date}: 필요 {qty}개, 남은 수량 {max(remaining, 0)}개라서 확정할 수 없습니다.")
    return ConfirmPlan(venue=venue, need=need)


def source_label(owner_customer_id: str | None, account: dict | None) -> str:
    """제안을 누가 냈는지 목록에 보일 이름. 주인이 없으면 운영팀 입력."""
    if not owner_customer_id:
        return "운영팀 입력"
    acc = account or {}
    if acc.get("kind") == "guest":
        return "미가입 손님"
    return "손님 · " + (acc.get("org_name") or "가입 손님")
