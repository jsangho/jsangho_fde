"""실습 06 PC Agent: 프로젝트 관리 MCP 서버(127.0.0.1:8016)의 tool 11개만으로 일한다 (DB·API 직접 접근 없음).
모델은 Claude haiku (OpenRouter 키 만료로 교체, ../_llm.py).
실행: ../../../../venv/bin/python pc_agent.py
"""
import asyncio
import sys
from pathlib import Path

from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _llm import MODEL, build_model  # noqa: E402

MCP_URL = "http://127.0.0.1:8016/mcp"
QUESTIONS = [
    "새로 올라온 Task(에이전트가 등록한 것)가 뭐가 있는지 알려줘.",
    "설계 문서에서 API 관련 내용을 찾아 읽고 주요 경로만 3줄로 정리해줘.",
    "프로젝트 A의 '로그인 API 테스트 작성' Task를 시작했어. 진행으로 바꾸고 진행률 10%로 해줘.",
    "프로젝트 A 기획 폴더에 '로그인 테스트 계획.md' 문서를 만들어줘. 성공·실패·잠금 세 경우를 테스트한다는 내용으로 짧게.",
]


async def main():
    tools = await MultiServerMCPClient({"pm": {"url": MCP_URL, "transport": "streamable_http"}}).get_tools()
    print("모델:", MODEL, "· MCP tool:", [t.name for t in tools])
    agent = create_agent(model=build_model(), tools=tools, system_prompt=(
        "너는 개발 프로젝트 관리 시스템을 MCP tool로만 다루는 PC Agent다. 한국어로 짧게 답한다. "
        "id를 모르면 list_projects · list_tasks로 먼저 찾는다. tool 결과에 없는 내용은 지어내지 않는다."))
    for q in QUESTIONS:
        res = await agent.ainvoke({"messages": [{"role": "user", "content": q}]})
        calls = [tc["name"] for m in res["messages"] for tc in (getattr(m, "tool_calls", None) or [])]
        print(f"\n❓ {q}\n🔧 {' → '.join(calls) or '(tool 없음)'}\n🤖 {res['messages'][-1].text}")


asyncio.run(main())
