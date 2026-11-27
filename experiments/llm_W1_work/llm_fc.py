"""행사 제안 문의 채점 + 장비·장소 조회 (function calling) 테스트.

베이스: llm_scoring_v2.py의 MODEL과 채점 시스템 프롬프트.
추가: 문의에 장비 이름이 있으면 get_equipment_stock, 장소와 날짜가 함께 있으면 get_venue_availability를 호출한다.
도구는 로컬 event_db.json(더미 데이터)을 조회하고, 결과를 바탕으로 채점 결과와 준비 가능 여부를 함께 답한다.
도구 호출 방식은 Anthropic Messages API의 tool use 순서를 그대로 따른다.
  1) tools를 넘겨 호출  2) stop_reason == "tool_use"이면 tool_use 블록을 실행  3) tool_result를 돌려보냄  4) 최종 텍스트 응답
"""

import json
import os
import random
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from llm_scoring_v2 import MODEL, SYSTEM_PROMPT as SCORE_SYSTEM_PROMPT

PROJECT_ROOT = Path(__file__).resolve().parents[2]  # 프로젝트 루트(.env)
load_dotenv(PROJECT_ROOT / ".env")

DB_PATH = Path(__file__).resolve().parent / "event_db.json"
MAX_TOOL_ROUNDS = 5

FC_SYSTEM_PROMPT = SCORE_SYSTEM_PROMPT + """

## 장비·장소 조회 (추가 규칙)

- 문의에 장비 이름이 있으면 get_equipment_stock으로 재고를 조회하세요. 장비 이름은 문의에 적힌 그대로 씁니다.
- 문의에 장소와 날짜가 함께 있으면 get_venue_availability로 예약 가능 여부와 수용 인원을 조회하세요. 날짜는 YYYY-MM-DD 형식으로 바꿔 씁니다. 연도가 없으면 2026년으로 봅니다.
- 장소나 날짜가 없으면 장소 조회는 하지 않습니다.
- 조회 결과 등록되지 않은 장비나 장소이면 그 사실을 알려 주세요.

## 출력 (조회 결과가 있을 때)

채점 결과를 먼저 한두 문장으로 쓰고, 이어서 장비 재고와 장소 예약 가능 여부를 한두 문장으로 씁니다. 부족한 장비나 예약된 장소가 있으면 그 이유를 쓰고, 문제가 없으면 준비할 수 있다고 씁니다. 표, 목록, 제목, 따옴표 같은 서식은 쓰지 않습니다."""

# 도구 정의: Anthropic tool use 형식 (name, description, input_schema)
TOOLS = [
    {
        "name": "get_equipment_stock",
        "description": "장비 이름으로 전체 보유 수량, 현재 사용 가능 수량, 비고를 조회합니다.",
        "input_schema": {
            "type": "object",
            "properties": {
                "item_name": {"type": "string", "description": "장비 이름. 예: 무선 마이크, 빔프로젝터"},
            },
            "required": ["item_name"],
        },
    },
    {
        "name": "get_venue_availability",
        "description": "장소 이름과 날짜로 예약 가능 여부, 수용 인원, 비고를 조회합니다.",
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


def load_db() -> dict:
    return json.loads(DB_PATH.read_text(encoding="utf-8"))


def _normalize(text: str) -> str:
    return text.replace(" ", "").lower()


def _find_key(table: dict, query: str) -> str | None:
    """정확히 일치하거나 공백을 무시하고 서로 포함하는 이름을 찾는다."""
    q = _normalize(query)
    for key in table:
        k = _normalize(key)
        if q == k or q in k or k in q:
            return key
    return None


def get_equipment_stock(item_name: str) -> dict:
    db = load_db()
    key = _find_key(db["equipment"], item_name)
    if key is None:
        return {"found": False, "item_name": item_name, "message": "등록되지 않은 장비입니다."}
    return {"found": True, "item_name": key, **db["equipment"][key]}


def get_venue_availability(venue_name: str, date: str) -> dict:
    db = load_db()
    key = _find_key(db["venues"], venue_name)
    if key is None:
        return {"found": False, "venue_name": venue_name, "message": "등록되지 않은 장소입니다."}
    venue = db["venues"][key]
    available = date not in venue["booked_dates"]
    return {
        "found": True,
        "venue_name": key,
        "date": date,
        "available": available,
        "capacity": venue["capacity"],
        "note": venue["note"],
    }


TOOL_FUNCS = {
    "get_equipment_stock": get_equipment_stock,
    "get_venue_availability": get_venue_availability,
}


def run_tool(name: str, tool_input: dict) -> dict:
    func = TOOL_FUNCS.get(name)
    if func is None:
        return {"error": f"알 수 없는 도구: {name}"}
    return func(**tool_input)


def score_with_tools(client: anthropic.Anthropic, inquiry: str) -> dict:
    messages = [{"role": "user", "content": inquiry}]
    tool_calls = []

    for _ in range(MAX_TOOL_ROUNDS):
        response = client.messages.create(
            model=MODEL,
            max_tokens=1024,
            system=FC_SYSTEM_PROMPT,
            tools=TOOLS,
            messages=messages,
        )
        if response.stop_reason != "tool_use":
            break

        # 모델의 tool_use 응답을 대화에 그대로 추가하고, 도구 실행 결과를 tool_result로 돌려보낸다.
        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type == "tool_use":
                output = run_tool(block.name, block.input)
                tool_calls.append({"name": block.name, "input": block.input, "output": output})
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": json.dumps(output, ensure_ascii=False),
                })
        messages.append({"role": "user", "content": results})

    text = "".join(block.text for block in response.content if block.type == "text").strip()
    return {"text": text, "tool_calls": tool_calls}


SAMPLE_QUESTIONS = [
    "12월 5일 대강당에서 밴드 공연을 하려고 합니다. 무선 마이크 4개와 음향 믹서가 필요합니다.",
    "야외 광장에서 12월 12일에 VR 체험존을 운영하고 싶습니다. VR 기기 6대가 필요합니다.",
    "소극장에서 12월 8일 연극 공연을 하고 싶습니다. 관객은 60명이고 무대 조명 세트 2개가 필요합니다.",
    "빔프로젝터 3대를 12월 10일 세미나에 쓰고 싶습니다. 장소는 아직 정하지 못했습니다.",
    "실내 체육관에서 12월 6일 드론 시범 퍼포먼스를 하고 싶습니다.",
    "행사 장소는 아직 정하지 못했고, 푸드트럭을 입점시키고 싶습니다.",
    "지하 연회장에서 12월 9일에 행사를 하고 싶습니다.",
    "12월 3일 소극장에서 국악 공연을 하고 싶습니다. 연주자 4명이 나오고 무선 마이크 3개가 필요합니다.",
]


def main() -> None:
    api_key = os.getenv("CLAUDE_API_KEY")
    if not api_key:
        raise SystemExit("CLAUDE_API_KEY가 .env 파일에 설정되어 있지 않습니다.")

    client = anthropic.Anthropic(api_key=api_key)
    question = random.choice(SAMPLE_QUESTIONS)
    result = score_with_tools(client, question)

    print(f"[문의] {question}")
    for call in result["tool_calls"]:
        print(f"[도구 호출] {call['name']}({json.dumps(call['input'], ensure_ascii=False)})")
    print(f"[응답] {result['text']}")


if __name__ == "__main__":
    main()
