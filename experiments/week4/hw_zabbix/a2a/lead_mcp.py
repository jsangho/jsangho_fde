"""총괄 Agent의 MCP 도구: 하위 에이전트를 A2A로 부른다 (허브형).

총괄 Agent(agent/ask_lead.sh, Claude haiku)는 이 도구 두 개만 쓴다.
- list_agents(): 하위 에이전트의 Agent Card(이름, 설명, skill)를 읽어 누가 무엇을 하는지 본다.
- ask_agent(agent, message): 그 에이전트에게 A2A SendMessage로 묻고 답을 받는다.

하위 에이전트: 장애 조사(9002, LLM), 보상(9003, 규칙), 배포(9004, 규칙), 개발(9005, LLM), 고객 안내(9006, 규칙 + LLM 초안), 가게·라이더 연락(9007, 규칙). 모두 읽기와 제안만 한다.
부른 기록은 LEAD_TRACE 파일(JSON 줄)에 남겨 ask_lead.sh가 끝에 보여 준다.

환경변수: AGENT_URLS(쉼표로 구분), LEAD_TRACE(기록 파일, 없으면 남기지 않음)
"""
import json
import logging
import os
import sys
import time
import uuid
from pathlib import Path

import httpx
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.client.errors import A2AClientError
from a2a.helpers import get_stream_response_text, new_text_message
from a2a.types import Role, SendMessageRequest
from mcp.server.fastmcp import FastMCP

DEFAULT_URLS = "http://127.0.0.1:9002,http://127.0.0.1:9003,http://127.0.0.1:9004,http://127.0.0.1:9005,http://127.0.0.1:9006,http://127.0.0.1:9007"
TIMEOUT = 180  # 장애 조사 Agent는 보통 10~30초, 최대 150초
mcp = FastMCP("lead-mcp")
logging.getLogger().setLevel(logging.WARNING)  # 카드·HTTP 요청 로그 끄기
logging.getLogger("httpx").setLevel(logging.WARNING)


def urls() -> list[str]:
    return [u.strip().rstrip("/") for u in os.environ.get("AGENT_URLS", DEFAULT_URLS).split(",") if u.strip()]


def trace(**kw) -> None:
    f = os.environ.get("LEAD_TRACE")
    if f:
        with Path(f).open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(kw, ensure_ascii=False) + "\n")


async def _cards(http: httpx.AsyncClient) -> list[tuple[str, object]]:
    out = []
    for u in urls():
        try:
            out.append((u, await A2ACardResolver(http, u).get_agent_card()))
        except (A2AClientError, httpx.HTTPError, OSError, ValueError) as e:
            out.append((u, e))
    return out


async def list_agents_impl() -> list[dict]:
    async with httpx.AsyncClient(timeout=10) as http:
        rows = []
        for u, c in await _cards(http):
            if isinstance(c, Exception):
                rows.append({"url": u, "error": f"연결하지 못함: {c}"})
            else:
                rows.append({"name": c.name, "description": c.description, "url": u,
                             "skills": [{"name": s.name, "description": s.description, "examples": list(s.examples)}
                                        for s in c.skills]})
        return rows


def _match(card, key: str) -> bool:
    k = key.strip().lower()
    return k in (card.name.lower(), *(s.name.lower() for s in card.skills), *(s.id.lower() for s in card.skills))


async def ask_agent_impl(agent: str, message: str) -> str:
    t0 = time.time()
    async with httpx.AsyncClient(timeout=TIMEOUT) as http:
        found = [(u, c) for u, c in await _cards(http) if not isinstance(c, Exception) and _match(c, agent)]
        if not found:
            trace(agent=agent, message=message, ok=False, sec=round(time.time() - t0, 1), answer="찾지 못함")
            return f"'{agent}' 에이전트를 찾지 못했어요(꺼져 있거나 이름이 달라요). list_agents로 이름을 확인하세요."
        u, card = found[0]
        try:
            client = await create_client(card, client_config=ClientConfig(streaming=False, httpx_client=http))
            msg = new_text_message(message, context_id=str(uuid.uuid4()), role=Role.ROLE_USER)
            answer = ""
            async for resp in client.send_message(SendMessageRequest(message=msg)):
                answer += get_stream_response_text(resp)
        except (A2AClientError, httpx.HTTPError, OSError) as e:
            answer = f"{card.name}에 묻지 못했어요: {e}"
            trace(agent=card.name, message=message, ok=False, sec=round(time.time() - t0, 1), answer=answer)
            return answer
    trace(agent=card.name, message=message, ok=True, sec=round(time.time() - t0, 1), answer=answer)
    return answer or "(빈 답)"


@mcp.tool()
async def list_agents() -> list[dict]:
    """일을 맡길 수 있는 하위 에이전트 목록(Agent Card): 이름, 설명, skill, 예시 질문."""
    return await list_agents_impl()


@mcp.tool()
async def ask_agent(agent: str, message: str) -> str:
    """하위 에이전트에게 A2A로 묻는다. agent는 list_agents의 name(예: 'Reward Agent') 또는 skill 이름(예: '보상안').
    message는 그 에이전트가 할 일을 한국어 한두 문장으로. 장애 번호를 알면 '장애 173'처럼 넣는다."""
    return await ask_agent_impl(agent, message)


if __name__ == "__main__":
    print("lead-mcp 시작", file=sys.stderr)
    mcp.run()
