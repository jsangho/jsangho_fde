"""행사 제안 문의 유형 판별 테스트.

제안 문의 1건을 받아 유형을 '공연', '체험', '판매' 중 하나로 판별한다.
실행할 때마다 미리 넣어 둔 가상의 문의 중 하나를 무작위로 골라 응답한다.
"""

import os
import random
from pathlib import Path

import anthropic
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]  # 프로젝트 루트(.env)
load_dotenv(PROJECT_ROOT / ".env")

MODEL = os.getenv("CLAUDE_MODEL_WORK") or "claude-haiku-5-5"  # 프로젝트 규칙: 개발 중 API 호출은 이 모델만 사용

SYSTEM_PROMPT = """당신은 행사 기획사의 제안 문의 분류 담당자입니다.
사용자 메시지는 행사 제안 문의이며, 그 제안에 답변하거나 수락하지 않습니다.

이 문의가 아래 세 유형 중 무엇에 해당하는지 판별하세요.
- 공연: 무대에서 보여 주거나 관객이 관람하는 것 (음악, 연극, 무용, 공연팀 초청 등)
- 체험: 참가자가 직접 해 보거나 만들어 보는 것 (워크숍, 클래스, 부스 체험, 게임 등)
- 판매: 물건이나 음식, 입장권 등을 사고파는 것 (팝업 스토어, 푸드트럭, 플리마켓 입점 등)

답변은 판별한 유형과 그렇게 판단한 이유를 한두 문장의 자연스러운 한국어로 쓰세요.
마크다운, 목록, 제목, 따옴표 같은 서식은 쓰지 마세요."""

SAMPLE_INQUIRIES = [
    "가을 축제 메인 무대에 재즈 밴드 두 팀을 초청하고 싶습니다. 공연 시간은 40분 정도입니다.",
    "어린이날 행사에서 도자기 물레 체험 부스를 운영하고 싶어요. 참가비는 1인 5천 원입니다.",
    "지역 특산물 장터를 열려고 합니다. 참여 농가가 직접 과일과 잼을 판매할 수 있는 부스를 제안드립니다.",
    "연극 동아리의 단편극 공연을 저녁 행사에 넣고 싶습니다. 관객 80명 규모의 소극장 공간이 필요합니다.",
    "직장인 대상 캘리그라피 원데이 클래스를 행사장에서 진행하고 싶습니다. 재료는 저희가 준비합니다.",
    "한정판 수제 캔들을 행사 기간 동안 현장에서 판매하고 싶습니다. 부스 두 곳을 요청드립니다.",
    "드론 축구 시범 경기를 보여 주는 퍼포먼스를 메인 스테이지에서 진행하고 싶습니다.",
    "VR 체험존을 설치해 방문객들이 직접 가상 암벽 등반을 해 볼 수 있게 하려고 합니다.",
    "행사장 한쪽에서 수제 맥주와 안주를 팔 푸드트럭을 입점시키고 싶습니다.",
    "행사 중간에 전통 국악 공연을 30분간 넣고 싶은데 가능한지 문의드립니다.",
]


def classify_inquiry(client: anthropic.Anthropic, inquiry: str) -> str:
    response = client.messages.create(
        model=MODEL,
        max_tokens=300,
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
    print(f"[판별] {classify_inquiry(client, inquiry)}")


if __name__ == "__main__":
    main()
