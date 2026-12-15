"""
실습 05 · MCP 서버 (로컬 HTTP)

실습 04에서 @tool로 만든 툴 2개를 MCP 서버로 옮긴 버전.
코드 안의 함수가 아니라, 별도 프로세스(HTTP 서버)가 툴을 제공한다.

실행:
    python mcp_server.py
접속 주소:
    http://127.0.0.1:8015/mcp   (Streamable HTTP)
"""
import ast
import operator
import os

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv()  # 같은 폴더의 .env에서 TAVILY_API_KEY 읽기 (키를 코드에 쓰지 않음)

mcp =FastMCP("lecture-tools", host="127.0.0.1", port=8015)

# 예제용 가상 날씨 데이터 (실제 API 대신)
WEATHER = {
    "서울": {"condition": "맑음", "temp_c": 3},
    "부산": {"condition": "흐림", "temp_c": 9},
    "제주": {"condition": "비", "temp_c": 12},
}


@mcp.tool()
def get_weather(city: str) -> str:
    """도시 이름을 받아 현재 날씨와 섭씨 기온을 알려준다. 예: 서울, 부산, 제주"""
    info = WEATHER.get(city)
    if info is None:
        return f"{city}의 날씨 정보가 없습니다. 지원 도시: {', '.join(WEATHER)}"
    return f"{city}: {info['condition']}, {info['temp_c']}°C"


# 안전한 계산기: 숫자와 + - * / ** ( ) 만 허용 (eval 사용 안 함)
_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub,
    ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos,
}


def _eval(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("숫자와 + - * / ** ( ) 만 사용할 수 있습니다.")


@mcp.tool()
def calculate(expression: str) -> str:
    """사칙연산 수식을 계산한다. 예: '3 * 9 / 5 + 32', '(12 + 8) * 3'"""
    try:
        result = _eval(ast.parse(expression, mode="eval").body)
        return f"{expression} = {result}"
    except Exception as e:
        return f"계산 실패: {e}"


# ──────────────────────────────────────────────
# Tavily API로 만든 웹 검색 툴
# Tavily도 공식 MCP 서버를 제공하지만, 여기서는 MCP를 직접 구축해보기 위해
# Tavily "API"를 감싸서 우리 MCP 서버의 툴로 만든다.
# 필요: .env 파일의 TAVILY_API_KEY  (https://www.tavily.com)
# ──────────────────────────────────────────────
_tavily = None


def _tavily_client():
    global _tavily
    if _tavily is None:
        key = os.environ.get("TAVILY_API_KEY")
        if not key:
            raise RuntimeError("TAVILY_API_KEY가 없습니다. .env 파일을 확인하세요.")
        from tavily import TavilyClient
        _tavily = TavilyClient(api_key=key)
    return _tavily


@mcp.tool()
def web_search(query: str, max_results: int = 5) -> str:
    """웹에서 최신 정보를 검색한다. 뉴스 · 최근 사건 · 모르는 사실을 확인할 때 사용. 결과는 제목 · URL · 요약."""
    try:
        res = _tavily_client().search(query=query, max_results=max_results)
    except Exception as e:
        return f"검색 실패: {e}"
    lines = []
    for i, r in enumerate(res.get("results", []), 1):
        lines.append(f"{i}. {r.get('title', '')}\n   {r.get('url', '')}\n   {r.get('content', '')[:300]}")
    return "\n".join(lines) or "검색 결과가 없습니다."


@mcp.tool()
def web_extract(url: str) -> str:
    """URL 하나의 본문 내용을 깔끔한 텍스트로 가져온다. 검색 결과의 페이지를 자세히 읽을 때 사용."""
    try:
        res = _tavily_client().extract(urls=url)
    except Exception as e:
        return f"본문 추출 실패: {e}"
    results = res.get("results", [])
    if not results:
        return f"본문을 가져오지 못했습니다: {url}"
    return results[0].get("raw_content", "")[:4000]


if __name__ == "__main__":
    print("MCP 서버 시작: http://127.0.0.1:8015/mcp")
    mcp.run(transport="streamable-http")
