"""실습 07 · 공통 코드

- build_model()   : OpenRouter LLM (실습 04 · 05와 동일)
- LangChainAgentExecutor : create_agent로 만든 Agent를 A2A 서버에 연결
- build_app()     : Agent Card + JSON-RPC 엔드포인트를 가진 A2A 서버 앱
"""
import os

from dotenv import load_dotenv
from langchain.agents import create_agent
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _llm import build_model  # noqa: E402  Claude haiku (OpenRouter 키 만료로 교체)
from langgraph.checkpoint.memory import InMemorySaver
from starlette.applications import Starlette

from a2a.helpers import new_text_message
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandlerV2
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill

load_dotenv()


def build_agent(system_prompt: str):
    """create_agent로 Agent 만들기 · 대화 기록은 checkpointer에 저장"""
    return create_agent(
        model=build_model(),
        tools=[],
        system_prompt=system_prompt,
        checkpointer=InMemorySaver(),
    )


class LangChainAgentExecutor(AgentExecutor):
    """A2A 요청이 오면 LangChain Agent를 실행하고 답을 돌려준다."""

    def __init__(self, agent):
        self.agent = agent

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        text = context.get_user_input()                       # 상대 Agent가 보낸 메시지
        result = await self.agent.ainvoke(
            {"messages": [{"role": "user", "content": text}]},
            config={"configurable": {"thread_id": context.context_id}},  # 같은 대화(context)면 기록 유지
        )
        answer = result["messages"][-1].text
        await event_queue.enqueue_event(new_text_message(answer, context_id=context.context_id))

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise NotImplementedError("cancel 미지원")


def build_card(name: str, description: str, skill: AgentSkill, port: int) -> AgentCard:
    """Agent Card: 이 Agent가 누구이고, 무엇을 할 수 있고, 어디로 접속하는지"""
    return AgentCard(
        name=name,
        description=description,
        version="1.0.0",
        supported_interfaces=[AgentInterface(url=f"http://127.0.0.1:{port}/", protocol_binding="JSONRPC", protocol_version="1.0")],
        capabilities=AgentCapabilities(streaming=False),
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain"],
        skills=[skill],
    )


def build_app(agent, card: AgentCard) -> Starlette:
    handler = DefaultRequestHandlerV2(
        agent_executor=LangChainAgentExecutor(agent),
        task_store=InMemoryTaskStore(),
        agent_card=card,
    )
    routes = create_agent_card_routes(card) + create_jsonrpc_routes(handler, rpc_url="/")
    return Starlette(routes=routes)
