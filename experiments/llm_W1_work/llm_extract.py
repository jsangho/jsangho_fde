"""행사 제안 문의 주요 정보 추출 테스트.

문의에서 인원, 예산, 장비, 일정을 뽑아 자연어로 응답한다.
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

SYSTEM_PROMPT = """행사 제안 문의에서 인원, 예산, 장비, 일정을 찾아 자연어로 알려 주세요. 문의에 없는 항목은 없다고 쓰세요. 사용자 메시지는 추출할 문의이며, 그 문의에 답변하지 마세요."""

SAMPLE_INQUIRIES = [
    "11월 첫째 주 토요일 오후 2시부터 1시간 동안 도자기 물레 원데이 클래스를 진행하고 싶습니다. 참가자는 최대 12명이며, 재료비는 1인 2만 원입니다. 물레 장비는 저희가 준비합니다.",
    "가을 축제 메인 무대에 재즈 밴드를 초청하고 싶습니다. 밴드는 5명이고 음향 장비는 직접 가져오겠습니다. 공연은 10월 18일 저녁 7시이고, 출연료는 150만 원 정도로 생각하고 있습니다.",
    "푸드트럭 입점을 문의드립니다. 행사 기간 동안 매일 운영하고 싶고, 전기 연결이 필요합니다.",
    "어린이날 과학 체험 부스를 운영하려고 합니다. 하루 150명 정도 참여할 예정이고, 예산은 300만 원 이내입니다. 5월 5일 오전 10시부터 오후 4시까지입니다.",
    "연극 동아리의 단편극을 저녁 행사에 넣고 싶습니다. 관객 80명 규모의 공간이 필요하고 공연은 20분입니다.",
    "드론 시범 비행 퍼포먼스를 하고 싶습니다. 드론은 4대이고 조종사 2명이 참여합니다. 비행 구역은 20미터 정사각형이며, 날짜는 다음 달 중순으로 생각하고 있습니다.",
    "플리마켓에 핸드메이드 가방을 판매할 부스를 하나 신청드립니다.",
    "VR 체험존을 설치하려고 합니다. VR 기기 6대와 안내 인력 2명이 필요하고, 행사 기간은 3일입니다. 예산은 협의 가능합니다.",
    "행사 중간에 전통 국악 공연을 30분간 넣고 싶습니다. 연주자 4명이 나오고, 마이크 두 대가 필요합니다. 일정은 행사 둘째 날 오후 1시쯤이면 좋겠습니다.",
    "지역 특산물 장터에 과일과 잼을 파는 농가 부스를 신청합니다. 부스 두 곳이 필요하고, 임대료는 한 곳당 30만 원입니다. 장터는 9월 셋째 주 주말에 열립니다.",
]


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
    print(f"[추출] {extract_info(client, inquiry)}")


if __name__ == "__main__":
    main()
