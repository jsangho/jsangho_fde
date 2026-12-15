"""4강 실습 01 · Routing (분기)

사용자 요청 → [분류 Agent] 종류 판단 → 기획 / 개발 / 일정 Agent 중 하나만 실행
- 분류는 가볍게 · 처리는 전문 Agent에게
- 분류 결과가 목록에 없으면 기본 Agent로

실행:  python 02_routing.py
"""
from common import ask, ask_json, show

# 전문 Agent들 · 역할(system prompt)만 다름
AGENTS = {
    "기획": "너는 서비스 기획자다. 화면 · 사용자 흐름 · 기능 범위 관점에서 답한다. 5줄 이내.",
    "개발": "너는 백엔드 개발자다. API · DB · 구현 방법 관점에서 답한다. 필요하면 API 경로를 제시한다. 5줄 이내.",
    "일정": "너는 PM이다. 일정 · 우선순위 · 담당자 배분 관점에서 답한다. 기간은 일 단위로. 5줄 이내.",
}
DEFAULT = "기획"

REQUESTS = [
    "Task에 '마감일' 필드를 추가하려면 API를 어떻게 바꿔야 해?",
    "다음 주까지 칸반 알림 기능을 끝내려면 누가 뭘 언제 해야 해?",
    "사용자 관리 화면에서 초대한 사람이 어떤 순서로 가입하게 할까?",
]


def route(request: str) -> dict:
    """분류 Agent · 요청 종류와 이유를 JSON으로"""
    return ask_json(
        f"너는 요청 분류기다. 요청을 {list(AGENTS)} 중 하나로 분류한다.",
        f"요청: {request}\n" '형식: {"type": "기획|개발|일정", "reason": "한 줄 이유"}',
    )


for req in REQUESTS:
    print("\n" + "=" * 60)
    print(f"🙋 요청: {req}")

    decision = route(req)
    kind = decision.get("type") if decision.get("type") in AGENTS else DEFAULT
    print(f"🔀 분류: {kind}  ({decision.get('reason')})")

    answer = ask(AGENTS[kind], req)  # 선택된 Agent 1개만 실행
    show(f"{kind} Agent 답변", answer)
