"""Agent 1 ↔ Agent 2 대화시키기 (A2A 클라이언트)

1) 두 Agent의 Agent Card 읽기 (/.well-known/agent-card.json)
2) 주제를 Agent 1에게 보내고, 답을 Agent 2에게, 다시 Agent 1에게 ... 번갈아 전달
"""
import asyncio
import uuid

import httpx
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.helpers import get_stream_response_text, new_text_message
from a2a.types import Role, SendMessageRequest

AGENT1_URL = "http://127.0.0.1:9101"
AGENT2_URL = "http://127.0.0.1:9102"
TOPIC = "프로젝트 관리 시스템에 '로그인' 기능을 넣으려고 해. 개발자 Agent와 이야기해서 정리해줘."
TURNS = 3


async def ask(client, text: str, context_id: str) -> str:
    """A2A로 메시지 보내고 답 받기 · 같은 context_id면 같은 대화로 이어짐"""
    msg = new_text_message(text, context_id=context_id, role=Role.ROLE_USER)
    answer = ""
    async for resp in client.send_message(SendMessageRequest(message=msg)):
        answer += get_stream_response_text(resp)
    return answer


async def connect(http, url, config):
    """Agent Card 읽기 → 카드 정보로 A2A 클라이언트 만들기"""
    card = await A2ACardResolver(http, url).get_agent_card()
    print(f"🪪 Agent Card: {card.name} · {card.description} · skill={card.skills[0].name}")
    return await create_client(card, client_config=config)


async def main():
    config = ClientConfig(streaming=False)
    async with httpx.AsyncClient(timeout=120) as http:
        planner = await connect(http, AGENT1_URL, config)
        developer = await connect(http, AGENT2_URL, config)

    ctx1, ctx2 = str(uuid.uuid4()), str(uuid.uuid4())   # Agent별 대화 ID
    print(f"\n🎯 주제: {TOPIC}\n")

    text = await ask(planner, TOPIC, ctx1)
    print(f"🧑‍💼 기획자 → 개발자: {text}\n")
    for _ in range(TURNS):
        text = await ask(developer, text, ctx2)
        print(f"👩‍💻 개발자 → 기획자: {text}\n")
        text = await ask(planner, text, ctx1)
        print(f"🧑‍💼 기획자 → 개발자: {text}\n")


if __name__ == "__main__":
    asyncio.run(main())
