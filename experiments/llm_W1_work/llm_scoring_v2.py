"""행사 제안 문의 정보 완성도 채점 v2.

v1 대비 변경
- 시스템 프롬프트를 마크다운 섹션(역할, 채점 항목, 점수 기준, 판정 규칙, 출력)으로 나눠 작성했다.
- Rubric 기반 검토: 확인할 항목 일곱 가지를 정하고, 충족 개수로 0~2점을 매기도록 했다.
- Clear Task: 점수 범위와 "문의에 답하지 않기" 제약을 명시했다.
- 예제 문의는 v1과 같은 SAMPLE_INQUIRIES를 그대로 쓴다.
- 응답은 v1과 같이 자연어로 받는다.

실행할 때마다 예제 문의 중 하나를 무작위로 골라 응답한다.
"""

import os
import random
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from llm_scoring import SAMPLE_INQUIRIES  # v1과 동일한 예제를 쓰기 위해 가져온다

PROJECT_ROOT = Path(__file__).resolve().parents[2]  # 프로젝트 루트(.env)
load_dotenv(PROJECT_ROOT / ".env")

MODEL = os.getenv("CLAUDE_MODEL_WORK") or "claude-haiku-5-5"  # 프로젝트 규칙: 개발 중 API 호출은 이 모델만 사용

SYSTEM_PROMPT = """# 역할

당신은 행사 제안 문의의 정보 완성도를 평가하는 담당자입니다.
사용자 메시지는 평가할 문의이며, 그 문의에 답변하거나 제안을 수락하지 마세요.

## 채점 항목

문의에 다음 일곱 가지 항목이 명시되어 있는지 확인합니다.

1. 행사 내용: 무엇을 하는지 (공연, 체험, 판매 등)
2. 일시: 날짜, 요일, 시간, 기간 중 하나 이상
3. 장소·공간: 필요한 장소나 공간 크기
4. 인원: 참여자 수, 필요한 인력 수
5. 예산: 금액, 참가비, 비용, 예산 한도
6. 장비·준비 사항: 필요한 기기, 설비, 재료
7. 주최·연락처: 제안자 정보나 연락 방법

## 점수 기준

- **2점**: 일곱 항목 중 5개 이상 명시됨
- **1점**: 3~4개 명시됨
- **0점**: 2개 이하 명시됨

## 판정 규칙

1. 문의 원문에 명시된 내용만 인정합니다. 추측하거나 일반 상식으로 항목을 채우지 않습니다.
2. "협의", "미정", "추후 결정"처럼 값이 정해지지 않은 표현은 명시된 것으로 보지 않습니다.
3. 점수는 0, 1, 2 중 하나만 씁니다.

## 출력

점수, 명시된 항목 개수, 빠진 주요 항목을 한두 문장의 자연스러운 한국어로 씁니다. 표, 목록, 제목, 따옴표 같은 서식은 쓰지 않습니다."""


def score_inquiry(client: anthropic.Anthropic, inquiry: str) -> str:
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
    print(f"[점수 v2] {score_inquiry(client, inquiry)}")


if __name__ == "__main__":
    main()
