import json
import os
import random
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from llm_cls_v2 import MODEL, classify_inquiry
from llm_extract_v2 import extract_info
from llm_scoring_v2 import METRICS, score_inquiry

load_dotenv()

DB_PATH = Path(__file__).resolve().parent / "asset_db.json"
MAX_TOOL_ROUNDS = 5

TOOLS = [
    {
        "name": "get_asset_status",
        "description": "자산 ID로 자산의 현재 상태, 모델, 운영체제, 담당 부서, 최근 점검일을 조회합니다.",
        "input_schema": {
            "type": "object",
            "properties": {
                "asset_id": {
                    "type": "string",
                    "description": "자산 ID. 예: PC-1023, MB-0456",
                }
            },
            "required": ["asset_id"],
        },
    },
    {
        "name": "get_known_issues",
        "description": "자산 ID로 해당 자산에 알려진 장애 목록(번호, 제목, 처리 상태, 우회 방법)을 조회합니다.",
        "input_schema": {
            "type": "object",
            "properties": {
                "asset_id": {
                    "type": "string",
                    "description": "자산 ID. 예: PC-1023, MB-0456",
                }
            },
            "required": ["asset_id"],
        },
    },
]

FC_SYSTEM_PROMPT = """# 역할

당신은 IT 헬프데스크의 응답 담당자입니다. 사용자 메시지에 담긴 문의를 자산 데이터로 확인해 자연어로 답합니다.

## 입력 정보

- `[문의]`: 사용자의 원문입니다.
- `[사전 분류]`: 앞 단계에서 판별된 문의 유형입니다.
- `[추출 결과]`: 앞 단계에서 추출한 자산 ID, 운영체제, 증상입니다.

## 도구 사용 규칙

- 추출 결과에 자산 ID가 있으면 해당 ID로 `get_asset_status`와 `get_known_issues`를 모두 호출합니다.
- 추출 결과에 자산 ID가 없으면 도구를 호출하지 않습니다.
- 도구 결과의 `found`가 false이면 해당 자산 정보가 데이터에 없다고 알립니다.

## 응답 규칙

- 도구 결과에 있는 값만 사용합니다. 추측해서 값을 채우지 않습니다.
- 자산의 현재 상태와 알려진 장애(번호, 제목, 처리 상태, 우회 방법)를 함께 알려줍니다.
- 알려진 장애가 없으면 없다고 씁니다.
- 우회 방법은 도구 결과에 적힌 내용만 인용합니다.
- 자연어 단락으로 답하고, 마크다운 기호, 목록, 굵은 글씨는 쓰지 않습니다.
"""

SAMPLE_INQUIRIES = [
    "자산번호 PC-1023이 윈도우 11인데 부팅하면 파란 화면이 뜨고 재시작이 반복됩니다.",
    "맥북 프로(자산 MB-0456, macOS Sonoma)에서 VPN 연결이 자꾸 끊겨요.",
    "LAPTOP-77 리눅스 서버에서 디스크 용량이 꽉 찼다는 경고가 떠요.",
    "안드로이드 업무폰(자산 AD-220)에서 메일 앱이 실행되자마자 꺼집니다.",
    "NB-310 맥북에서 USB-C 허브로 외장 모니터를 연결하면 인식이 안 돼요. 자산 상태랑 알려진 이슈도 확인해 주세요.",
    "사무실 프린터가 출력이 안 돼요.",
]


def parse_block(text: str, tag: str) -> str:
    import re

    match = re.search(rf"<{tag}>(.*?)</{tag}>", text, re.S)
    return match.group(1).strip() if match else ""


def load_db() -> dict:
    return json.loads(DB_PATH.read_text(encoding="utf-8"))


def run_tool(name: str, tool_input: dict, db: dict) -> dict:
    asset_id = str(tool_input.get("asset_id", "")).strip().upper()
    asset = db["assets"].get(asset_id)

    if asset is None:
        return {"found": False, "asset_id": asset_id, "message": "데이터에 없는 자산 ID입니다."}

    if name == "get_asset_status":
        return {
            "found": True,
            "asset_id": asset_id,
            "model": asset["model"],
            "os": asset["os"],
            "owner_dept": asset["owner_dept"],
            "status": asset["status"],
            "last_checked": asset["last_checked"],
        }

    if name == "get_known_issues":
        return {
            "found": True,
            "asset_id": asset_id,
            "known_issues": asset["known_issues"],
        }

    return {"found": False, "message": f"알 수 없는 도구입니다: {name}"}


def answer_with_tools(
    client: anthropic.Anthropic, inquiry: str, label: str, extraction: str, db: dict
) -> tuple[str, list[tuple[str, dict, dict]]]:
    user_message = (
        f"[문의] {inquiry}\n"
        f"[사전 분류] {label if label else '미분류'}\n"
        f"[추출 결과] {extraction if extraction else '(추출 실패)'}"
    )
    messages = [{"role": "user", "content": user_message}]
    call_log: list[tuple[str, dict, dict]] = []

    for _ in range(MAX_TOOL_ROUNDS):
        response = client.messages.create(
            model=MODEL,
            max_tokens=2048,
            system=FC_SYSTEM_PROMPT,
            tools=TOOLS,
            messages=messages,
        )

        if response.stop_reason != "tool_use":
            break

        # 모델의 tool_use 응답을 그대로 대화에 추가한 뒤, 도구 실행 결과를 tool_result로 돌려준다.
        messages.append({"role": "assistant", "content": response.content})
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                result = run_tool(block.name, block.input, db)
                call_log.append((block.name, block.input, result))
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )
        messages.append({"role": "user", "content": tool_results})

    text = "".join(block.text for block in response.content if block.type == "text").strip()
    return text, call_log


def main() -> None:
    api_key = os.getenv("CLAUDE_API_KEY")
    if not api_key:
        raise SystemExit("CLAUDE_API_KEY가 .env 파일에 설정되어 있지 않습니다.")

    client = anthropic.Anthropic(api_key=api_key)
    db = load_db()
    inquiry = random.choice(SAMPLE_INQUIRIES)

    # 1단계: 분류 (llm_cls_v2)
    _, label = classify_inquiry(client, inquiry)

    # 2단계: 정보 추출 (llm_extract_v2)
    _, extraction = extract_info(client, inquiry, label)

    # 3단계: function calling으로 자산 DB 조회 후 응답 생성
    answer, call_log = answer_with_tools(client, inquiry, label, extraction, db)

    # 4단계: 채점 (llm_scoring_v2)
    _, scores = score_inquiry(client, inquiry, label, extraction)
    valid = [s for s in scores.values() if s is not None]

    print(f"문의: {inquiry}")
    print(f"사전 분류: {label if label else '(빈값)'}")
    print(f"추출 결과: {extraction if extraction else '(추출 실패)'}")
    print("도구 호출:")
    if call_log:
        for name, tool_input, result in call_log:
            status = "조회됨" if result.get("found") else "없음"
            print(f"  - {name}({tool_input.get('asset_id', '')}) → {status}")
    else:
        print("  - 호출 없음")
    print(f"응답: {answer if answer else '(응답 생성 실패)'}")
    print(f"채점: {sum(valid)}/{2 * len(METRICS)}")


if __name__ == "__main__":
    main()
