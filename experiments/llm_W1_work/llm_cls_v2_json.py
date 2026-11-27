"""행사 제안 유형 분류 v2 - 구조화 출력(JSON Schema) 버전.

llm_cls_v2.py와 시스템 프롬프트는 같다. 차이는 출력 방식뿐이다.
- 텍스트 태그(<answer>) 대신, Structured Outputs(output_config.format, JSON Schema)로 JSON을 받는다.
- 평가 스크립트가 읽을 수 있도록 결과는 '<answer>라벨</answer>' 텍스트로 돌려준다.
"""

import json

from llm_cls_v2 import MODEL, SYSTEM_PROMPT  # noqa: F401  (프롬프트는 v2와 동일)

LABELS = ["공연", "체험", "판매", "판단 어려움"]

SCHEMA = {
    "type": "object",
    "properties": {
        "reasoning": {"type": "string"},
        "label": {"type": "string", "enum": LABELS},
    },
    "required": ["reasoning", "label"],
    "additionalProperties": False,
}


def classify_inquiry(client, inquiry: str) -> str:
    response = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": inquiry}],
    )
    data = json.loads(text_of(response))
    return f"<answer>{data.get('label', '')}</answer>"


def text_of(response) -> str:
    return "".join(b.text for b in response.content if b.type == "text").strip()
