"""행사 계획 채점 v5 - 구조화 출력(JSON Schema) 버전.

llm_scoring_plan_v5.py와 시스템 프롬프트는 같다. 차이는 출력 방식뿐이다.
- Structured Outputs(output_config.format, JSON Schema)로 계획 완성도와 운영 위험을 정수(0~2)로 받는다.
- 평가 스크립트가 읽을 수 있도록 결과는 '계획 완성도: n' 줄로 돌려준다.
"""

import json

from llm_scoring_plan_v5 import MODEL, SYSTEM_PROMPT  # noqa: F401  (프롬프트는 v5와 동일)

SCHEMA = {
    "type": "object",
    "properties": {
        "계획완성도": {"type": "integer", "enum": [0, 1, 2]},
        "운영위험": {"type": "integer", "enum": [0, 1, 2]},
    },
    "required": ["계획완성도", "운영위험"],
    "additionalProperties": False,
}


def score_plan(client, inquiry: str) -> str:
    response = client.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=SYSTEM_PROMPT,
        output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": inquiry}],
    )
    data = json.loads("".join(b.text for b in response.content if b.type == "text"))
    return f"계획 완성도: {data.get('계획완성도')}\n운영 위험: {data.get('운영위험')}"
