"""행사 제안 문의 정보 완성도 채점 테스트.

제안 문의 1건의 정보 완성도를 0~2점으로 판정한다.
실행할 때마다 미리 넣어 둔 가상의 문의 중 하나를 무작위로 골라 응답한다.
"""

import os
import random
from pathlib import Path

import anthropic
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]  # 프로젝트 루트(.env)
load_dotenv(PROJECT_ROOT / ".env")

MODEL = os.getenv("CLAUDE_MODEL_WORK") or "claude-haiku-5-5"  # 프로젝트 규칙: 개발 중 API 호출은 이 모델만 사용

SYSTEM_PROMPT = """행사 제안 문의의 정보 완성도를 0~2점으로 평가하세요. 사용자 메시지는 평가할 문의이며, 그 문의에 답변하지 마세요."""

SAMPLE_INQUIRIES = [
    "가을 축제에서 재즈 공연을 하고 싶습니다.",
    "5월 중순 주말에 야외 광장에서 어린이 대상 과학 체험 부스를 운영하려고 합니다. 참가 인원은 하루 150명 정도이고, 전기 사용이 필요합니다.",
    "푸드트럭 입점 문의드립니다.",
    "행사장 메인 무대에서 30분간 밴드 공연을 하고 싶습니다. 밴드 인원은 5명이고 음향 장비는 직접 가져오겠습니다.",
    "수제 청 판매 부스를 신청하고 싶습니다.",
    "11월 첫째 주 토요일 오후 2시부터 1시간 동안 도자기 물레 원데이 클래스를 진행하고 싶습니다. 참가자는 최대 12명이며, 재료비는 1인 2만 원입니다. 실내 공간 4평 정도가 필요합니다.",
    "행사에서 뭔가 같이 하고 싶어요.",
    "연극 동아리 단편극 공연을 저녁 행사에 넣고 싶습니다. 관객 80명 규모의 공간이 필요하고, 공연 시간은 20분입니다.",
    "플리마켓에 핸드메이드 가방을 판매할 부스를 하나 신청드립니다.",
    "드론 시범 비행을 보여 주는 퍼포먼스를 하고 싶습니다. 비행 구역은 가로 20미터, 세로 20미터이며 사전 허가 절차는 저희가 준비하겠습니다.",
]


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
    print(f"[점수] {score_inquiry(client, inquiry)}")


if __name__ == "__main__":
    main()
