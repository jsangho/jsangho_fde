import os
import random

import anthropic
from dotenv import load_dotenv

load_dotenv()

MODEL = "claude-haiku-5-5"

SYSTEM_PROMPT = (
    "당신은 AI 문의의 정보 완성도를 평가하는 심사자입니다. "
    "사용자 메시지는 질문이 아니라 평가 대상인 AI 문의입니다. 문의 내용에 답변하지 마세요. "
    "문의가 문제 해결에 필요한 정보를 얼마나 담고 있는지 0, 1, 2 중 하나의 점수로 판정하고, "
    "점수 숫자만 응답하세요."
)

SAMPLE_INQUIRIES = [
    "챗봇이 답변을 자꾸 틀리게 해요. 고쳐주세요.",
    "사내 문서 검색용 RAG를 만들려는데 어떤 벡터 DB를 쓰면 좋을까요? 문서는 PDF 약 5,000건이고 한국어 위주입니다.",
    "GPT 응답이 느린데 왜 그런가요?",
    "Claude API로 고객 상담 요약을 자동화하고 싶습니다. 일일 상담 건수는 300건 정도이고, 요약 결과는 CRM에 저장해야 합니다. 응답 지연은 10초 이내가 목표입니다.",
    "AI 모델 쓰는 법 알려줘.",
    "프롬프트를 어떻게 바꿔야 JSON 형식으로 잘 나오나요? 현재는 설명문이 섞여서 파싱이 실패합니다.",
    "AI 도입 검토 중입니다.",
    "tool use 호출 시 인자가 빠지는 경우가 있습니다. 도구 정의는 name, description, input_schema만 넣었고 required 필드는 지정하지 않았습니다.",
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

    print(f"문의: {inquiry}")
    print(f"점수: {score_inquiry(client, inquiry)}")


if __name__ == "__main__":
    main()
