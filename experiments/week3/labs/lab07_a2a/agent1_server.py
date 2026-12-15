"""Agent 1 · 기획자 (A2A 서버, http://127.0.0.1:9101)"""
import uvicorn
from a2a.types import AgentSkill

from a2a_common import build_agent, build_app, build_card

PORT = 9101

agent = build_agent(
    "너는 서비스 기획자 Agent다. 개발자 Agent와 대화하며 기능을 구체화한다. "
    "한 번에 2~3문장으로 짧게 말하고, 필요한 것을 질문하거나 결정한다. 한국어로 답한다."
)

card = build_card(
    name="Planner Agent",
    description="서비스 기획자 Agent · 요구사항을 정리하고 기능을 구체화",
    skill=AgentSkill(id="plan", name="기능 기획", description="요구사항 정리 · 기능 정의 · 우선순위 결정",
                     tags=["기획"], examples=["로그인 기능을 기획해줘"]),
    port=PORT,
)

if __name__ == "__main__":
    uvicorn.run(build_app(agent, card), host="127.0.0.1", port=PORT)
