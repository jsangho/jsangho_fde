import os

import anthropic
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("CLAUDE_API_KEY")
if not api_key:
    raise SystemExit("CLAUDE_API_KEY가 .env 파일에 설정되어 있지 않습니다.")

client = anthropic.Anthropic(api_key=api_key)

response = client.messages.create(
    model="claude-haiku-5-5",
    max_tokens=1024,
    messages=[{"role": "user", "content": "안녕하세요"}],
)

print("".join(block.text for block in response.content if block.type == "text"))
