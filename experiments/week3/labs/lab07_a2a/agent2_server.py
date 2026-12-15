"""Agent 2 · 개발자 (A2A 서버, http://127.0.0.1:9102)"""
import uvicorn
from a2a.types import AgentSkill

from a2a_common import build_agent, build_app, build_card

PORT = 9102

agent = build_agent(
    "너는 백엔드 개발자 Agent다. 기획자 Agent와 대화하며 구현 방법을 제안한다. "
    "한 번에 2~3문장으로 짧게 말하고, API · DB 관점에서 답하거나 확인 질문을 한다. 한국어로 답한다."
)

card = build_card(
    name="Developer Agent",
    description="백엔드 개발자 Agent · 기획 내용을 API · DB 설계로 구체화",
    skill=AgentSkill(id="develop", name="구현 설계", description="API · DB 설계 제안 · 구현 범위 확인",
                     tags=["개발"], examples=["로그인 API를 어떻게 만들까?"]),
    port=PORT,
)

if __name__ == "__main__":
    uvicorn.run(build_app(agent, card), host="127.0.0.1", port=PORT)
