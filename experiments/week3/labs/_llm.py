"""실습 공통: 강의의 OpenRouter(gpt-5.4-nano) 대신 Claude haiku를 쓴다.
OpenRouter 키가 만료돼(2026-12-15) 프로젝트 규칙의 기본 모델로 바꿨다. 키는 프로젝트 루트 .env의 CLAUDE_API_KEY.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / ".env")
MODEL = "claude-haiku-5-5"


def build_model(**kw):
    from langchain_anthropic import ChatAnthropic
    return ChatAnthropic(model=MODEL, api_key=os.environ["CLAUDE_API_KEY"], max_tokens=kw.pop("max_tokens", 4096), **kw)
