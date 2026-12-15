"""3강 실습 04 · LangChain create_agent + 툴 2개(날씨·계산기). 강의 lecture/04_langchain_create_agent.ipynb.
모델만 OpenRouter gpt-5.4-nano → Claude haiku (../_llm.py). 질문 4개, LLM 호출 약 10번.
실행: venv/bin/python experiments/week3/labs/lab04_agent/agent_tools.py
"""
import ast
import operator
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _llm import MODEL, build_model  # noqa: E402
from langchain.agents import create_agent  # noqa: E402
from langchain.tools import tool  # noqa: E402

WEATHER = {"서울": {"condition": "맑음", "temp_c": 3}, "부산": {"condition": "흐림", "temp_c": 9}, "제주": {"condition": "비", "temp_c": 12}}


@tool
def get_weather(city: str) -> str:
    """도시 이름을 받아 현재 날씨와 섭씨 기온을 알려준다. 예: 서울, 부산, 제주"""
    info = WEATHER.get(city)
    if info is None:
        return f"{city}의 날씨 정보가 없습니다. 지원 도시: {', '.join(WEATHER)}"
    return f"{city}: {info['condition']}, {info['temp_c']}°C"


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}


def _eval(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("숫자와 + - * / ** ( ) 만 사용할 수 있습니다.")


@tool
def calculate(expression: str) -> str:
    """사칙연산 수식을 계산한다. 예: '3 * 9 / 5 + 32', '(12 + 8) * 3'"""
    try:
        return f"{expression} = {_eval(ast.parse(expression, mode='eval').body)}"
    except Exception as e:
        return f"계산 실패: {e}"


print(get_weather.invoke({"city": "서울"}))
print(calculate.invoke({"expression": "3 * 9 / 5 + 32"}))

agent = create_agent(
    model=build_model(),
    tools=[get_weather, calculate],
    system_prompt="너는 친절한 한국어 비서야. 날씨는 반드시 get_weather 툴로, 계산은 반드시 calculate 툴로 확인한 뒤 답해.",
)
print(f"모델: {MODEL}\n")


def ask(q):
    result = agent.invoke({"messages": [{"role": "user", "content": q}]})
    print(f"🙋 질문: {q}")
    for m in result["messages"]:
        if m.type == "ai" and m.tool_calls:
            for c in m.tool_calls:
                print(f"🔧 툴 호출: {c['name']}({c['args']})")
        elif m.type == "tool":
            print(f"📦 툴 결과 [{m.name}]: {m.content}")
    print(f"🤖 최종 답: {result['messages'][-1].text}\n" + "-" * 60)


for q in ["부산 날씨 어때?", "(128 + 72) * 3 은 얼마야?", "제주 기온을 화씨로 바꾸면 몇 도야?", "에이전트가 뭔지 한 줄로 설명해줘",
          # 강의에 더한 질문: 툴에 없는 도시 → 지어내지 않는지
          "대구 날씨 알려줘"]:
    ask(q)
