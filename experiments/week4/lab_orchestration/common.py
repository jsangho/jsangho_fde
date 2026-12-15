"""4강 실습 01~04 · 공통 코드

- build_model() : OpenRouter LLM (3강 실습 04 · 05 · 07과 동일)
- ask()         : Agent 1개 호출 = 역할(system) + 요청(user) → 답 텍스트
- ask_json()    : 답을 JSON으로 받기 (Agent끼리 주고받는 데이터)
- aask()        : ask()의 비동기 버전 (병렬 실행용)
- show()        : 단계별 출력 도우미

이 실습의 "Agent" = 역할(system prompt)이 정해진 LLM 호출 1번
→ 패턴(연결 · 분기 · 병렬 · 지휘 · 평가)의 흐름이 잘 보이도록 툴 없이 단순하게 구성
"""
import json
import os
import re

from dotenv import load_dotenv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "week3" / "labs"))
from _llm import MODEL, build_model  # noqa: E402  Claude haiku (OpenRouter 키 만료로 교체)

load_dotenv()

# 이어지는 시나리오: 3강 실습 06 "개발 프로젝트 관리 시스템"
SERVICE = (
    "우리 서비스는 '개발 프로젝트 관리 시스템'이다. "
    "화면: 대시보드 · 프로젝트 목록 · 간트차트 · 칸반 · 문서 · 사용자 관리 · 서비스 내 에이전트. "
    "Task 상태: todo(대기) · doing(진행) · review(검토) · done(완료). "
    "구성: React 프론트엔드 · Node.js(Express) + SQLite 백엔드 · MCP 서버."
)


llm = build_model()


def _messages(role: str, request: str):
    return [
        {"role": "system", "content": f"{role}\n\n[배경] {SERVICE}\n한국어로 짧게 답해."},
        {"role": "user", "content": request},
    ]


def ask(role: str, request: str) -> str:
    """Agent 1번 호출: 역할 + 요청 → 답"""
    return llm.invoke(_messages(role, request)).text


async def aask(role: str, request: str) -> str:
    """비동기 호출 · asyncio.gather로 여러 Agent를 동시에 실행할 때 사용"""
    return (await llm.ainvoke(_messages(role, request))).text


def ask_json(role: str, request: str):
    """JSON으로 답 받기 · 다음 Agent나 코드가 그대로 읽을 수 있게"""
    text = ask(role + "\n반드시 JSON만 출력해. 설명 · 코드블록 표시 없이.", request)
    match = re.search(r"[\[{].*[\]}]", text, re.S)  # 앞뒤 군더더기 제거
    return json.loads(match.group(0) if match else text)


def show(title: str, body) -> None:
    """단계 제목 + 내용 출력 (dict · list는 보기 좋게)"""
    if not isinstance(body, str):
        body = json.dumps(body, ensure_ascii=False, indent=2)
    print(f"\n── {title} ──\n{body}")
