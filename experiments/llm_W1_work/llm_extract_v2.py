"""행사 제안 문의 주요 정보 추출 v2.

v1 대비 변경
- 시스템 프롬프트를 마크다운 섹션(역할, 추출 항목, 규칙)으로 나눠 작성했다.
- Clear Task: 추출 항목 네 가지와 각 항목의 정의를 명시했다.
- Grounding·Abstention: 원문 근거를 인용하게 하고, 원문에 없으면 "없음"으로 답하게 했다.
- 예제는 v1과 같은 SAMPLE_INQUIRIES를 그대로 쓴다.

실행할 때마다 예제 문의 중 하나를 무작위로 골라 응답한다.
"""

import os
import random
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from llm_extract import SAMPLE_INQUIRIES  # v1과 동일한 예제를 쓰기 위해 가져온다

PROJECT_ROOT = Path(__file__).resolve().parents[2]  # 프로젝트 루트(.env)
load_dotenv(PROJECT_ROOT / ".env")

MODEL = os.getenv("CLAUDE_MODEL_WORK") or "claude-haiku-5-5"  # 프로젝트 규칙: 개발 중 API 호출은 이 모델만 사용

SYSTEM_PROMPT = """# 역할

당신은 행사 제안 문의에서 주요 정보를 추출하는 담당자입니다.
사용자 메시지는 추출 대상 문의이며, 그 문의에 답변하거나 제안을 수락하지 마세요.

## 추출 항목

- **인원**: 참여자 수, 필요한 인력 수. 예: "최대 12명", "안내 인력 2명"
- **예산**: 금액, 비용, 예산 한도. 금액 없이 "협의"만 적혀 있으면 금액은 없음으로 쓰고, 협의 가능하다는 내용만 적습니다.
- **장비**: 행사에 필요한 기기나 설비. 예: "VR 기기 6대", "마이크 2대"
- **일정**: 날짜, 요일, 시간, 기간

## 규칙

1. 문의 원문에 적힌 내용만 씁니다. 추측하거나 일반 상식으로 값을 채우지 않습니다.
2. 각 항목의 근거가 되는 원문 표현을 큰따옴표로 함께 인용합니다.
3. 원문에 없는 항목은 "없음"이라고 씁니다. 예: 인원이 어디에도 적혀 있지 않으면 "인원: 없음"입니다.
4. 금액은 "원", 인원은 "명" 단위로 정리하고, 근거 인용은 원문 그대로 둡니다.
5. 날짜나 시간이 상대적으로만 적혀 있으면("다음 달 중순") 그대로 옮기고, 구체적인 날짜로 바꾸지 않습니다.

## 출력

인원, 예산, 장비, 일정 순서로 항목마다 한 줄씩 자연어로 씁니다. 표나 코드블록은 쓰지 않습니다."""


def extract_info(client: anthropic.Anthropic, inquiry: str) -> str:
    response = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": inquiry}],
    )
    return "".join(block.text for block in response.content if block.type == "text").strip()


def main() -> None:
    api_key = os.getenv("CLAUDE_API_KEY")
    if not api_key:
        raise SystemExit("CLAUDE_API_KEY가 .env 파일에 설정되어 있지 않습니다.")

    client = anthropic.Anthropic(api_key=api_key)
    inquiry = random.choice(SAMPLE_INQUIRIES)

    print(f"[문의] {inquiry}")
    print(f"[추출 v2] {extract_info(client, inquiry)}")


if __name__ == "__main__":
    main()
