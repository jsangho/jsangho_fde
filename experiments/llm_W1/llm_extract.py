import os
import random

import anthropic
from dotenv import load_dotenv

load_dotenv()

MODEL = "claude-haiku-5-5"

SYSTEM_PROMPT = (
    "당신은 IT 문의에서 주요 정보를 추출합니다. "
    "사용자 메시지에서 자산 ID(asset_id), 운영체제(os), 증상(symptom)을 찾아 "
    "목록이나 마크다운 없이 한두 문장의 자연어로만 답하세요. 정보가 없으면 '없음'이라고 쓰세요."
)

SAMPLE_INQUIRIES = [
    "자산번호 PC-1023이 윈도우 11인데 부팅하면 파란 화면이 뜨고 재시작이 반복됩니다.",
    "맥북 프로(자산 MB-0456, macOS Sonoma)에서 VPN 연결이 자꾸 끊겨요.",
    "사무실 프린터가 출력이 안 돼요.",
    "LAPTOP-77 리눅스 서버에서 디스크 용량이 꽉 찼다는 경고가 떠요.",
    "안드로이드 업무폰(자산 AD-220)에서 메일 앱이 실행되자마자 꺼집니다.",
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

    print(f"문의: {inquiry}")
    print(f"추출: {extract_info(client, inquiry)}")


if __name__ == "__main__":
    main()
