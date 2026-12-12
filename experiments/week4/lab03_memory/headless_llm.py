"""API 키 없이 Claude Code 헤드리스(`claude -p`)로 LangChain 채팅 모델을 흉내 낸다.

`claude -p`는 로그인한 Claude 구독으로 돌아간다(API 키 불필요). LangChain 도구 호출 형식은 직접
지원하지 않으므로, 도구 목록을 프롬프트에 넣고 `--json-schema`로 아래 JSON만 받게 한 뒤
AIMessage(tool_calls=...)로 바꾼다.

    {"content": "사용자에게 할 말", "tool_calls": [{"name": "도구", "args": {...}}]}

한계
- 호출마다 프로세스를 새로 띄우므로 느리다(한 번에 수 초).
- 대화 전체를 매번 글로 다시 보낸다(상태는 LangGraph checkpointer가 들고 있다).
- Claude Code 자체 도구는 끈다(--tools ""). 에이전트 도구는 LangGraph가 실행한다.
"""

from __future__ import annotations

import json
import os
import subprocess
import uuid
from typing import Any, Sequence

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.utils.function_calling import convert_to_openai_tool

SCHEMA = {
    "type": "object",
    "properties": {
        "content": {"type": "string"},
        "tool_calls": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"name": {"type": "string"}, "args": {"type": "object"}},
                "required": ["name", "args"],
            },
        },
    },
    "required": ["content", "tool_calls"],
}

PROTOCOL = """

# 응답 형식 (반드시 지킬 것)
너에게는 직접 실행할 수 있는 도구가 없다. 위 '함수 목록'의 함수는 바깥 프로그램이 대신 실행한다.
함수를 쓰고 싶으면 직접 호출하지 말고, 최종 JSON의 tool_calls 배열에 적어서 요청한다.
최종 출력은 JSON 하나다: {"content": "...", "tool_calls": [{"name": 함수 이름, "args": {인자}}]}
- 함수가 필요하면 tool_calls에 적는다. 그러면 바깥 프로그램이 실행하고 결과를 '[도구 결과]'로 돌려준다. content는 비워도 된다.
- 결과를 받아 답할 수 있으면 tool_calls는 []로 두고 content에 최종 답을 쓴다.
- 이미 같은 인자로 요청해 결과를 받은 함수는 다시 요청하지 않는다.
- '함수를 쓸 수 없다'고 말하지 않는다. 요청은 언제나 tool_calls로 하면 된다.
"""

TOOLS_HEADER = "\n# 함수 목록 (tool_calls로 요청, 바깥 프로그램이 실행)\n"


def _render(messages: Sequence[BaseMessage]) -> tuple[str, str]:
    """(시스템 프롬프트, 대화 기록 글)로 바꾼다."""
    system, lines = [], []
    for m in messages:
        if isinstance(m, SystemMessage):
            system.append(m.text)
        elif isinstance(m, HumanMessage):
            lines.append(f"[사용자]\n{m.text}")
        elif isinstance(m, AIMessage):
            if m.text:
                lines.append(f"[어시스턴트]\n{m.text}")
            for tc in m.tool_calls:
                lines.append(f"[어시스턴트 도구 호출] {tc['name']}({json.dumps(tc['args'], ensure_ascii=False)}) id={tc['id']}")
        elif isinstance(m, ToolMessage):
            lines.append(f"[도구 결과 id={m.tool_call_id}]\n{m.text}")
        else:
            lines.append(f"[{m.type}]\n{m.text}")
    lines.append("[어시스턴트 차례] 위 대화에 이어 JSON으로 답하라.")
    return "\n\n".join(system), "\n\n".join(lines)


class HeadlessClaude(BaseChatModel):
    model: str = "haiku"
    timeout: int = 180
    tools: list[dict] = []
    calls: int = 0  # 이 객체로 부른 횟수(확인용)

    @property
    def _llm_type(self) -> str:
        return "claude-code-headless"

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> "HeadlessClaude":
        return self.model_copy(update={"tools": [convert_to_openai_tool(t)["function"] for t in tools]})

    def _run_cli(self, system: str, prompt: str) -> dict:
        env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "CLAUDE_API_KEY")}
        cmd = [
            "claude", "-p",
            "--model", self.model,
            "--output-format", "json",
            "--no-session-persistence",
            "--setting-sources", "",
            "--tools", "",
            "--system-prompt", system,
            "--json-schema", json.dumps(SCHEMA),
        ]
        proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=self.timeout, env=env,
                              cwd=os.path.dirname(os.path.abspath(__file__)))
        if proc.returncode != 0:
            raise RuntimeError(f"claude -p 실패({proc.returncode}): {proc.stderr.strip() or proc.stdout[:500]}")
        out = json.loads(proc.stdout)
        if out.get("is_error"):
            raise RuntimeError(f"claude -p 오류: {out.get('result')}")
        data = out.get("structured_output")
        if data is None:  # 구조화 출력이 없으면 result 글에서 JSON을 찾는다.
            text = out.get("result", "")
            data = json.loads(text[text.find("{"): text.rfind("}") + 1])
        return data

    def _generate(self, messages: list[BaseMessage], stop=None, run_manager=None, **kwargs: Any) -> ChatResult:
        system, prompt = _render(messages)
        if self.tools:
            system += TOOLS_HEADER + "\n".join(json.dumps(t, ensure_ascii=False) for t in self.tools)
        system += PROTOCOL
        data = self._run_cli(system, prompt)
        self.calls += 1
        names = {t["name"] for t in self.tools}
        tool_calls = [
            {"name": tc["name"], "args": tc.get("args") or {}, "id": f"call_{uuid.uuid4().hex[:12]}", "type": "tool_call"}
            for tc in data.get("tool_calls") or []
            if tc.get("name") in names
        ]
        msg = AIMessage(content=data.get("content", ""), tool_calls=tool_calls)
        return ChatResult(generations=[ChatGeneration(message=msg)])
