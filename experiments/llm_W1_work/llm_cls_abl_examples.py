"""분류 한 변수 실험 (변수: 예시).

베이스라인(llm_cls.py)의 시스템 프롬프트에 예시 섹션만 추가한다. 다른 것은 바꾸지 않는다.
"""

from llm_cls import MODEL, SYSTEM_PROMPT as BASE_PROMPT, classify_inquiry as _classify  # noqa: F401

SYSTEM_PROMPT = BASE_PROMPT + """

## 예시

- 문의: "재즈 밴드 두 팀을 메인 무대에 초청하고 싶습니다." → 공연. 무대에서 밴드가 연주하는 것이 중심입니다.
- 문의: "어린이 대상 비누 만들기 클래스를 운영하고 싶습니다." → 체험. 참가자가 직접 만드는 활동이 중심입니다.
- 문의: "무대 앞에서 수제 쿠키 시식과 판매를 함께 하고 싶습니다." → 판매. 무대 활동이 있어도 쿠키를 파는 것이 주된 목적입니다."""


def classify_inquiry(client, inquiry: str) -> str:
    response = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": inquiry}],
    )
    return "".join(block.text for block in response.content if block.type == "text").strip()
