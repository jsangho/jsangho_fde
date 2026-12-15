"""장애 조사 Agent를 A2A 서버로 띄운다 (3강 실습 07의 구조를 그대로 따른다).

- Agent Card: http://127.0.0.1:9002/.well-known/agent-card.json  (skill: 장애 조사)
- 요청이 오면 서버 Agent(agent/ask.sh, Claude haiku + MCP 도구만)를 실행해 답을 돌려준다.
- 바깥에 열지 않는다(127.0.0.1). 배포 Agent는 같은 서버에서 부른다.

실행: ~/hw_zabbix/a2a/.venv/bin/python ~/hw_zabbix/a2a/investigator_server.py
환경변수: A2A_PORT(기본 9002), ASK_CMD(기본 ../agent/ask.sh, 테스트에서는 가짜로 바꾼다)
"""
import asyncio
import os
from pathlib import Path

import uvicorn
from a2a.helpers import new_text_message
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandlerV2
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill
from starlette.applications import Starlette

HERE = Path(__file__).resolve().parent
PORT = int(os.environ.get("A2A_PORT", "9002"))
TIMEOUT = 150  # ask.sh는 보통 10~20초


def ask_cmd() -> str:
    return os.environ.get("ASK_CMD", str(HERE.parent / "agent" / "ask.sh"))


class InvestigatorExecutor(AgentExecutor):
    """A2A 요청이 오면 서버 Agent(ask.sh)에게 묻고 답을 A2A 메시지로 돌려준다."""

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        question = context.get_user_input()
        try:
            p = await asyncio.create_subprocess_exec(ask_cmd(), question, stdout=asyncio.subprocess.PIPE,
                                                     stderr=asyncio.subprocess.STDOUT)
            out, _ = await asyncio.wait_for(p.communicate(), TIMEOUT)
            answer = out.decode("utf-8", "replace").strip() or "답이 비어 있어요."
            if p.returncode:
                answer = f"조사 실패(종료 코드 {p.returncode}): {answer[-300:]}"
        except asyncio.TimeoutError:
            p.kill()
            answer = f"조사 시간이 {TIMEOUT}초를 넘어 멈췄어요."
        await event_queue.enqueue_event(new_text_message(answer, context_id=context.context_id))

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise NotImplementedError("cancel 미지원")


def build_card(port: int = PORT) -> AgentCard:
    return AgentCard(
        name="Incident Investigator Agent",
        description="배달앱 장애 조사 Agent · Zabbix와 주문 기록을 MCP 도구로 읽어 원인과 피해를 보고 (읽기만 함)",
        version="1.0.0",
        supported_interfaces=[AgentInterface(url=f"http://127.0.0.1:{port}/", protocol_binding="JSONRPC",
                                             protocol_version="1.0")],
        capabilities=AgentCapabilities(streaming=False),
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain"],
        skills=[AgentSkill(id="investigate", name="장애 조사",
                           description="배포·장애 시간대의 열린 장애, 사유별 실패율, 실제 피해 시간, 피해 고객 수를 조사",
                           tags=["장애", "Zabbix", "MCP"],
                           examples=["12:00부터 배포 뒤 실패율이 올랐어. 원인과 피해를 알려줘"])],
    )


def build_app(port: int = PORT) -> Starlette:
    card = build_card(port)
    handler = DefaultRequestHandlerV2(agent_executor=InvestigatorExecutor(), task_store=InMemoryTaskStore(),
                                      agent_card=card)
    return Starlette(routes=create_agent_card_routes(card) + create_jsonrpc_routes(handler, rpc_url="/"))


if __name__ == "__main__":
    uvicorn.run(build_app(), host="127.0.0.1", port=PORT, log_level="warning")
