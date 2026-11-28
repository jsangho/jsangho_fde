import os
import random

import anthropic
from dotenv import load_dotenv

load_dotenv()

MODEL = "claude-haiku-5-5"

SYSTEM_PROMPT = (
    "당신은 IT 헬프데스크의 문의 분류 담당자입니다. "
    "사용자가 보낸 IT 문의를 읽고 다음 4가지 중 하나로 판별하세요: "
    "장애, 권한, 사용법, 기타. "
    "장애는 시스템이나 서비스가 동작하지 않거나 오류가 나는 경우, "
    "권한은 접근, 계정, 승인 등 권한과 관련된 경우, "
    "사용법은 기능이 어떻게 동작하는지 또는 사용 방법을 묻는 경우, "
    "기타는 위 3가지에 해당하지 않는 경우입니다. "
    "응답은 마크다운이나 목록 없이 자연어 한두 문장으로 작성하세요. "
    "예: '이 문의는 장애로 판단됩니다. 프린터가 연결되지 않아 출력이 안 되는 상황입니다.'"
)

SAMPLE_INQUIRIES = [
    "사내 메일 서버에 접속이 안 되고 계속 타임아웃 에러가 납니다.",
    "공유 폴더에 접근하려는데 권한이 없다고 나옵니다. 승인 요청은 어떻게 하나요?",
    "엑셀에서 피벗 테이블을 만드는 방법을 알고 싶어요.",
    "점심 메뉴 추천 시스템 같은 게 있나요?",
    "VPN을 연결했는데 사내 웹사이트가 열리지 않습니다.",
    "신규 입사자 계정을 만들어야 하는데 어느 부서에 요청하면 되나요?",
    "회의실 예약 시스템에서 반복 일정은 어떻게 등록하나요?",
    "오늘 아침부터 결재 시스템이 500 에러를 반환합니다.",
]


def classify_inquiry(client: anthropic.Anthropic, inquiry: str) -> str:
    response = client.messages.create(
        model=MODEL,
        max_tokens=512,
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

    print(f"문의: {inquiry}")
    print(f"응답: {classify_inquiry(client, inquiry)}")


if __name__ == "__main__":
    main()
