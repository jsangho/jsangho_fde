"""행사 제안 분석 규칙: 분류 이름, 추출 항목 정리, 장비 이름 찾기, 조건 검사, 종합 점수, 조회 기록 이름.
외부 모듈을 import하지 않는다(날짜 읽기와 이름 찾기는 domain.proposals를 쓴다)."""

import json
import re

from apps.event_desk.domain.entities.proposals import find_key, parse_event_date

EVENT_LABELS = ["공연", "체험", "판매"]
EVENT_FIELDS = ["장소", "인원", "예산", "장비", "일정"]
WINDOW_TURNS = 4  # 대화 기록은 최근 이 턴 수만 모델에 보낸다


def label_of(data: dict) -> str:
    label = data.get("label", "")
    return label if label in EVENT_LABELS else "판단 어려움"


def normalize_fields(data: dict) -> dict:
    fields = {}
    for key in EVENT_FIELDS:
        value = str(data.get(key, "")).strip()
        fields[key] = "없음" if not value or value.startswith("없음") else value
    fields["장비목록"] = [str(x).strip() for x in data.get("장비목록", []) if str(x).strip()]
    return fields


def clean_equipment_name(raw: str) -> str:
    """'무선 마이크 4개'에서 수량 단위를 떼어 장비 이름만 남긴다."""
    return re.sub(r"\s*\d+\s*(대|개|세트|병|권|장|벌|통|명)?$", "", raw).strip() or raw


def equipment_names(fields: dict, registered: dict) -> list:
    """이번 요청에서 재고를 볼 장비 이름 목록. 등록된 장비는 등록 이름으로, 아니면 정리한 이름으로 남긴다."""
    names: list = []
    text = fields.get("장비", "없음")
    if text != "없음":
        compact = text.replace(" ", "").lower()
        names += [k for k in registered if k.replace(" ", "").lower() in compact]
    for raw in fields.get("장비목록", []) or []:
        n = clean_equipment_name(raw)
        key = find_key(registered, n)
        if key is None:
            if n not in names:
                names.append(n)
        elif key not in names:
            names.append(key)
    return names


def venue_fact_key(venue: str, date: str) -> str:
    return f"장소 {venue} {date}"


def equipment_fact_key(name: str) -> str:
    return f"장비 {name}"


def context_block(facts: dict) -> str:
    """대화 원문에는 도구 결과가 없으므로, 실제로 한 조회 결과를 매 턴 함께 보낸다."""
    lines = [f"- {key}: {_dump(v)}" for key, v in facts.items()]
    return "[조회 기록]\n" + ("\n".join(lines) or "없음") + "\n\n[현재 요청]"


def _dump(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def combined_score(scores: dict) -> int | None:
    """종합 점수: 계획 완성도 + (2 - 운영 위험). 둘 다 있을 때만 계산한다."""
    plan, risk = scores["계획 완성도"], scores["운영 위험"]
    return plan + (2 - risk) if plan is not None and risk is not None else None


def check_conditions(fields: dict, facts: dict, calls: list, equip_names: list) -> list:
    """인원, 장비, 일정이 조건을 맞추는지 검사한다. 모델 판단에 기대지 않고 조회 결과와 추출 값만 비교한다.
    facts는 세션의 조회 기록, calls는 이번 턴의 도구 호출이다. 반환: [{"구분": "위반" | "부족", "항목", "내용"}]"""
    issues = []
    venues, equipment = [], {}
    # 장소 예약은 날짜별이라 이번 턴에 조회한 것만 본다. 장비 재고는 세션 조회 기록 전체를 본다.
    for c in calls:
        r = c["result"]
        if c["name"] == "get_venue_availability":
            if r.get("found"):
                venues.append(r)
            else:
                issues.append({"구분": "부족", "항목": "장소", "내용": f"'{r['venue_name']}'은(는) 등록되지 않은 장소라 예약 가능 여부를 확인하지 못했습니다."})
    for key, r in facts.items():
        if "item_name" in r and key[3:] in equip_names:  # 이번 요청의 장비만 본다
            if r.get("found"):
                equipment[r["item_name"]] = r
            else:
                issues.append({"구분": "부족", "항목": "장비", "내용": f"'{r['item_name']}'은(는) 등록되지 않은 장비라 재고를 확인하지 못했습니다."})

    for v in venues:
        name = v["venue_name"]
        if not v["available"]:
            issues.append({"구분": "위반", "항목": "일정·장소", "내용": f"{name}은(는) {v['date']}에 이미 예약되어 있습니다."})
        m = re.search(r"(\d[\d,]*)\s*명", fields.get("인원", ""))
        if m and int(m.group(1).replace(",", "")) > v["capacity"]:
            issues.append({"구분": "위반", "항목": "인원", "내용": f"인원 {m.group(1)}명이 {name}의 수용 인원 {v['capacity']}명을 넘습니다."})

    for name, r in equipment.items():
        m = re.search(re.escape(name) + r"\s*(\d+)", fields.get("장비", ""))
        if m and int(m.group(1)) > r["available"]:
            where = f"{r['date']}에 " if r.get("date") else ""
            issues.append({"구분": "부족", "항목": "장비", "내용": f"{name} {m.group(1)}개가 필요하지만 {where}사용 가능 수량은 {r['available']}개입니다."})

    if fields.get("인원") == "없음":
        issues.append({"구분": "부족", "항목": "인원", "내용": "인원 정보가 없습니다."})
    if fields.get("일정") == "없음":
        issues.append({"구분": "부족", "항목": "일정", "내용": "일정 정보가 없습니다."})
    return issues


def date_of(fields: dict) -> str | None:
    return parse_event_date(fields.get("일정", ""))
