"""
API 키 없이 MCP 서버 연결만 확인하는 스크립트.
LLM 없이 툴 목록을 받아오고, 툴을 직접 한 번씩 호출해본다.

실행 (mcp_server.py가 켜져 있어야 함):
    python check_mcp.py
"""
import asyncio

from langchain_mcp_adapters.client import MultiServerMCPClient


async def main():
    client = MultiServerMCPClient(
        {"lecture-tools": {"url": "http://127.0.0.1:8015/mcp", "transport": "streamable_http"}}
    )
    tools = {t.name: t for t in await client.get_tools()}
    print("툴 목록:", list(tools))
    for name, t in tools.items():
        print(f"- {name}: {t.description}")

    print("\n[get_weather]", text(await tools["get_weather"].ainvoke({"city": "제주"})))
    print("[calculate]", text(await tools["calculate"].ainvoke({"expression": "12 * 9 / 5 + 32"})))
    # Tavily 웹 검색 (서버의 .env에 TAVILY_API_KEY가 있어야 함)
    print("[web_search]\n" + text(await tools["web_search"].ainvoke({"query": "Model Context Protocol", "max_results": 2})))


def text(result):
    """MCP 툴 결과(문자열 또는 content 블록 리스트)에서 텍스트만 꺼내기"""
    if isinstance(result, list):
        return "\n".join(b.get("text", "") for b in result if isinstance(b, dict))
    return str(result)


if __name__ == "__main__":
    asyncio.run(main())
