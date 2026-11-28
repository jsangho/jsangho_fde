"""분류 한 변수 실험 (변수: 판정 규칙).

베이스라인(llm_cls.py)의 시스템 프롬프트에 판정 규칙 섹션만 추가한다. 다른 것은 바꾸지 않는다.
"""

from llm_cls import MODEL, SYSTEM_PROMPT as BASE_PROMPT, classify_inquiry as _classify  # noqa: F401

SYSTEM_PROMPT = BASE_PROMPT + """

## 판정 규칙

1. 세 유형 중 정확히 하나를 고릅니다.
2. 여러 유형에 걸치면 문의의 주된 목적을 기준으로 고릅니다. 예: 무대에서 공연하면서 물건도 파는 제안은 주된 목적이 판매인지 공연인지 문의의 중심 내용으로 판단합니다.
3. 문의에 없는 내용을 추측해서 유형을 정하지 않습니다.
4. 문의가 너무 짧아 판단할 수 없으면 "판단 어려움"이라고 답하고, 이유를 한 문장으로 씁니다."""


def classify_inquiry(client, inquiry: str) -> str:
    response = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": inquiry}],
    )
    return "".join(block.text for block in response.content if block.type == "text").strip()
