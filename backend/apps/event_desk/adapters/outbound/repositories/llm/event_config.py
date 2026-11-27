"""행사 제안 LLM 계약: 도구 정의와 구조화 출력 스키마. 모델에 보내는 형식이라 어댑터에 둔다."""

from apps.event_desk.domain.entities.event_rules import EVENT_FIELDS, EVENT_LABELS

EVENT_TOOLS = [
    {
        "name": "get_equipment_stock",
        "description": "장비 이름으로 현재 사용자 데이터의 전체 보유 수량, 사용 가능 수량, 비고를 조회합니다.",
        "input_schema": {
            "type": "object",
            "properties": {"item_name": {"type": "string", "description": "장비 이름. 예: 무선 마이크, 빔프로젝터"}},
            "required": ["item_name"],
        },
    },
    {
        "name": "get_venue_availability",
        "description": "장소 이름과 날짜로 현재 사용자 데이터의 예약 가능 여부, 수용 인원, 비고를 조회합니다.",
        "input_schema": {
            "type": "object",
            "properties": {
                "venue_name": {"type": "string", "description": "장소 이름. 예: 대강당, 소극장"},
                "date": {"type": "string", "description": "날짜 (YYYY-MM-DD). 예: 2026-12-05"},
            },
            "required": ["venue_name", "date"],
        },
    },
]


EVENT_CLASSIFY_SCHEMA = {
    "type": "object",
    "properties": {
        "reasoning": {"type": "string", "description": "단계: 1) 문의의 주된 목적 2) 목적을 보여 주는 근거 3) 판정"},
        "label": {"type": "string", "enum": EVENT_LABELS + ["판단 어려움"]},
    },
    "required": ["reasoning", "label"],
    "additionalProperties": False,
}
EVENT_EXTRACT_SCHEMA = {
    "type": "object",
    "properties": {
        **{f: {"type": "string"} for f in EVENT_FIELDS},
        "장비목록": {"type": "array", "items": {"type": "string"}, "description": "필요한 장비 이름 하나씩 (수량 포함)"},
    },
    "required": list(EVENT_FIELDS) + ["장비목록"],
    "additionalProperties": False,
}
EVENT_PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "확인항목": {"type": "string", "description": "계획 완성도 7개 항목을 하나씩 확인한 결과"},
        "위험신호": {"type": "string", "description": "운영 위험 신호 6개를 하나씩 확인한 결과"},
        "계획완성도": {"type": "integer", "enum": [0, 1, 2]},
        "운영위험": {"type": "integer", "enum": [0, 1, 2]},
    },
    "required": ["확인항목", "위험신호", "계획완성도", "운영위험"],
    "additionalProperties": False,
}
