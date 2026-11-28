"""행사 제안 정보 추출 v4 - 구조화 출력(JSON Schema) 버전.

llm_extract_v4.py와 시스템 프롬프트는 같다. 차이는 출력 방식뿐이다.
- Structured Outputs(output_config.format, JSON Schema)로 인원, 예산, 장비, 일정을 JSON으로 받는다.
- 평가 스크립트가 읽을 수 있도록 결과는 '항목: 값' 줄로 돌려준다.
"""

import json

from llm_extract_v4 import MODEL, SYSTEM_PROMPT  # noqa: F401  (프롬프트는 v4와 동일)

FIELDS = ["인원", "예산", "장비", "일정"]

SCHEMA = {
    "type": "object",
    "properties": {f: {"type": "string", "description": f"{f} 값 또는 없음"} for f in FIELDS},
    "required": FIELDS,
    "additionalProperties": False,
}


def extract_info(client, inquiry: str) -> str:
    response = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": inquiry}],
    )
    data = json.loads("".join(b.text for b in response.content if b.type == "text"))
    return "\n".join(f"{f}: {data.get(f, '없음')}" for f in FIELDS)
