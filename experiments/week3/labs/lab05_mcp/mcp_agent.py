"""
실습 05 · MCP 서버에 연결하는 LangChain Agent

로컬 HTTP MCP 서버(mcp_server.py)에서 툴 목록을 받아와
create_agent에 등록하고 호출한다.

사전 준비:
    1) 다른 터미널에서 MCP 서버 실행:  python mcp_server.py
    2) .env 파일에 키 입력 (.env.example 참고, .env는 git에 올리지 않음)
         TAVILY_API_KEY=tvly-...
         OPENROUTER_KEY=sk-or-...
실행:
    python mcp_agent.py
"""
import asyncio
import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _llm import MODEL, build_model  # Claude haiku (OpenRouter 키 만료로 교체)

load_dotenv()  # 같은 폴더의 .env에서 OPENROUTER_KEY 읽기

MCP_URL = "http://127.0.0.1:8015/mcp"


def print_steps(question, result):
    print(f"\n🙋 질문: {question}")
    for msg in result["messages"]:
        if msg.type == "ai" and msg.tool_calls:
            for call in msg.tool_calls:
                print(f"🔧 툴 호출: {call['name']}({call['args']})")
        elif msg.type == "tool":
            content = msg.content
            if isinstance(content, list):  # content 블록 리스트면 텍스트만
                content = "\n".join(b.get("text", "") for b in content if isinstance(b, dict))
            print(f"📦 툴 결과 [{msg.name}]: {content[:300]}")
    print(f"🤖 최종 답: {result['messages'][-1].text}")


async def main():
    # 1. MCP 서버에 연결해서 툴 목록 가져오기
    client = MultiServerMCPClient(
        {
            "lecture-tools": {
                "url": MCP_URL,
                "transport": "streamable_http",
            }
        }
    )
    tools = await client.get_tools()
    print("모델:", MODEL)
    print("MCP 서버에서 받은 툴:", [t.name for t in tools])

    # 2. 받아온 툴을 create_agent에 그대로 등록 (실습 04와 동일)
    agent = create_agent(
        model=build_model(),
        tools=tools,
        system_prompt=(
            "너는 친절한 한국어 비서야. "
            "날씨는 반드시 get_weather 툴로, 계산은 반드시 calculate 툴로 확인한 뒤 답해. "
            "최신 정보나 모르는 사실은 web_search로 찾고, 필요하면 web_extract로 본문을 읽어. "
            "웹에서 찾은 내용은 출처 URL을 함께 알려줘."
        ),
    )

    # 3. 질문하기 (MCP 툴은 비동기로 호출되므로 ainvoke 사용)
    for question in [
        "부산 날씨 어때?",
        "(128 + 72) * 3 은 얼마야?",
        "제주 기온을 화씨로 바꾸면 몇 도야?",
        "MCP(Model Context Protocol)에 대한 최신 소식 3개만 출처와 함께 알려줘",
    ]:
        result = await agent.ainvoke({"messages": [{"role": "user", "content": question}]})
        print_steps(question, result)


if __name__ == "__main__":
    asyncio.run(main())
