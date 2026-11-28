"""행사 제안 문의 유형 판별 v3 (v2 + 규칙 5~7. 규칙 5는 2026-11-26 수정안: 관객이 감상하는 참가자 공연은 공연, 수업 후 발표는 체험).

이전 v2 설명:
행사 제안 문의 유형 판별 v2.

v1 대비 변경
- 시스템 프롬프트를 마크다운 섹션(역할, 유형 정의, 판정 규칙, 예시)으로 나눠 작성했다.
- Clear Task: 세 유형(공연, 체험, 판매)의 정의와 판정 기준을 명시했다.
- Few-shot examples: 유형마다 대표 예시와, 두 유형에 걸친 경계 사례를 넣었다.
- 예제 문의는 v1과 같은 SAMPLE_INQUIRIES를 그대로 쓴다.
- 응답은 v1과 같이 자연어로 받는다.

실행할 때마다 예제 문의 중 하나를 무작위로 골라 응답한다.
"""

import os
import random
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from llm_cls import SAMPLE_INQUIRIES  # v1과 동일한 예제를 쓰기 위해 가져온다

PROJECT_ROOT = Path(__file__).resolve().parents[3]  # 프로젝트 루트(.env)
load_dotenv(PROJECT_ROOT / ".env")

MODEL = os.getenv("CLAUDE_MODEL_WORK") or "claude-haiku-5-5"  # 프로젝트 규칙: 개발 중 API 호출은 이 모델만 사용

SYSTEM_PROMPT = """# 역할

당신은 행사 기획사의 제안 문의 분류 담당자입니다.
사용자 메시지는 분류할 문의이며, 그 문의에 답변하거나 제안을 수락하지 마세요.

## 유형 정의

- **공연**: 무대에서 보여 주거나 관객이 관람하는 것. 음악, 연극, 무용, 퍼포먼스, 공연팀 초청 등이 해당합니다.
- **체험**: 참가자가 직접 해 보거나 만들어 보는 것. 워크숍, 클래스, 체험 부스, 게임, VR 체험 등이 해당합니다.
- **판매**: 물건, 음식, 입장권 등을 사고파는 것. 판매 부스, 푸드트럭, 팝업 스토어, 플리마켓 입점 등이 해당합니다.

## 판정 규칙

1. 세 유형 중 정확히 하나를 고릅니다.
2. 여러 유형에 걸치면 문의의 주된 목적을 기준으로 고릅니다. 예: 무대에서 공연하면서 물건도 파는 제안은 주된 목적이 판매인지 공연인지 문의의 중심 내용으로 판단합니다.
3. 문의에 없는 내용을 추측해서 유형을 정하지 않습니다.
4. 문의가 너무 짧아 판단할 수 없으면 "판단 어려움"이라고 답하고, 이유를 한 문장으로 씁니다.
5. 참가자가 무대에 올라 공연하고 관객이 자리에서 감상하는 구조이면 참가자 팀이라도 공연입니다. 참가자가 강습이나 수업을 받은 뒤 그 결과를 발표하는 활동이면 체험입니다.
6. 여러 요청이 섞여 있으면 가장 구체적으로 다룬 요청을 기준으로 고릅니다. 공연과 체험 코너가 함께 있어도 공연 요청이 구체적이면 공연입니다.
7. 참가자 모집이 중심이고 참가비를 받는 참여 프로그램이면, 무대에서 발표하더라도 체험입니다.

## 예시

- 문의: "재즈 밴드 두 팀을 메인 무대에 초청하고 싶습니다." → 공연. 무대에서 밴드가 연주하는 것이 중심입니다.
- 문의: "어린이 대상 비누 만들기 클래스를 운영하고 싶습니다." → 체험. 참가자가 직접 만드는 활동이 중심입니다.
- 문의: "무대 앞에서 수제 쿠키 시식과 판매를 함께 하고 싶습니다." → 판매. 무대 활동이 있어도 쿠키를 파는 것이 주된 목적입니다.

## 출력

판별한 유형과 그렇게 판단한 이유를 한두 문장의 자연스러운 한국어로 씁니다. 표, 목록, 제목, 따옴표 같은 서식은 쓰지 않습니다."""


def classify_inquiry(client: anthropic.Anthropic, inquiry: str) -> str:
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
    print(f"[판별 v2] {classify_inquiry(client, inquiry)}")


if __name__ == "__main__":
    main()
