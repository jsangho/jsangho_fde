"""Anthropic Messages API 어댑터. 모델 이름과 클라이언트는 호출 시점에 찾는다(테스트가 바꿔 끼울 수 있도록).
고정 지시문에는 캐시 표시를 달고, 호출마다 걸린 시간과 토큰 수를 사용량 기록으로 돌려준다."""

import json
import time
from dataclasses import dataclass, field
from typing import Callable


def cached(text: str) -> list:
    """고정 지시문 블록에 캐시 breakpoint를 단다."""
    return [{"type": "text", "text": text, "cache_control": {"type": "ephemeral"}}]


def usage_row(stage: str, resp, ms: float) -> dict:
    u = resp.usage
    return {
        "stage": stage,
        "input": u.input_tokens or 0,
        "cache_write": getattr(u, "cache_creation_input_tokens", 0) or 0,
        "cache_read": getattr(u, "cache_read_input_tokens", 0) or 0,
        "output": u.output_tokens or 0,
        "ms": round(ms, 1),
    }


def text_of(resp) -> str:
    return "".join(b.text for b in resp.content if b.type == "text").strip()


@dataclass
class AnthropicTurn:
    stop_reason: str
    blocks: list
    text: str
    assistant_content: object
    usage: dict = field(default_factory=dict)


class AnthropicGateway:
    def __init__(self, client: Callable, model: Callable[[], str]):
        self._client = client
        self._model = model

    def chat(self, stage, system, tools, messages):
        t0 = time.perf_counter()
        resp = self._client().messages.create(
            model=self._model(),
            max_tokens=2048,
            system=cached(system),
            tools=tools,
            messages=messages,
        )
        usage = usage_row(stage, resp, (time.perf_counter() - t0) * 1000)
        blocks = []
        for b in resp.content:
            if b.type == "text":
                blocks.append({"type": "text", "text": b.text})
            elif b.type == "tool_use":
                blocks.append({"type": "tool_use", "id": b.id, "name": b.name, "input": b.input})
        return AnthropicTurn(stop_reason=resp.stop_reason, blocks=blocks, text=text_of(resp),
                             assistant_content=resp.content, usage=usage)

    def structured(self, stage, system, user_text, schema, effort=None):
        t0 = time.perf_counter()
        output_config = {"format": {"type": "json_schema", "schema": schema}}
        if effort:
            output_config["effort"] = effort
        resp = self._client().messages.create(
            model=self._model(),
            max_tokens=2048,
            system=cached(system),
            output_config=output_config,
            messages=[{"role": "user", "content": user_text}],
        )
        text = text_of(resp)
        data = json.loads(text) if text else {}
        return data, usage_row(stage, resp, (time.perf_counter() - t0) * 1000)
