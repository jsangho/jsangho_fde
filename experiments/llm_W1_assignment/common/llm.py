"""과제 공통 Claude 호출 래퍼.

- 기본 모델은 claude-haiku-5-5다 (프로젝트 CLAUDE.md 규칙).
- 다른 모델은 .env에 CLAUDE_MODEL을 CLAUDE_API_KEY와 함께 적었을 때만 쓴다. 모델 지정이 키와 같은 파일에 있어서,
  키를 바꾸면 모델 허용도 그 키 기준으로 정해진다.
- API 키는 프로젝트 루트 .env의 CLAUDE_API_KEY_ASSIGNMENT에서만 읽는다 (CLAUDE_API_KEY는 쓰지 않는다).
  이 키가 없으면 실행을 멈춘다. 값은 출력하지 않는다.
"""

import os
from pathlib import Path

import anthropic

DEFAULT_MODEL = "claude-haiku-5-5"
ENV_PATH = Path(__file__).resolve().parents[3] / ".env"


def _load_env_value(name: str) -> str | None:
    if os.environ.get(name):
        return os.environ[name]
    if not ENV_PATH.exists():
        return None
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith(f"{name}="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None


def _load_key() -> str:
    # 과제 전용 키. 프로젝트 공용 CLAUDE_API_KEY는 과제에서 쓰지 않는다.
    key = _load_env_value("CLAUDE_API_KEY_ASSIGNMENT")
    if not key:
        raise RuntimeError(f"CLAUDE_API_KEY_ASSIGNMENT not set in {ENV_PATH}; 과제 키를 따로 설정해야 실행된다.")
    return key


MODEL = _load_env_value("CLAUDE_MODEL") or DEFAULT_MODEL


_client = None


def client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=_load_key())
    return _client


def ask(system: str, user: str, max_tokens: int = 2048) -> tuple[str, dict]:
    """텍스트 응답과 사용량(usage)을 돌려준다.

    temperature는 넣지 않는다. 이 SDK/모델 조합에서 인자를 받지 않는다.
    """
    resp = client().messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
    usage = {
        "input_tokens": resp.usage.input_tokens,
        "output_tokens": resp.usage.output_tokens,
    }
    return text, usage
