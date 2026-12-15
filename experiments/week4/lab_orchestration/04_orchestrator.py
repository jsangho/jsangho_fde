"""4강 실습 03 · Orchestrator-Workers (지휘 · 작업 Agent)

목표 → [지휘 Agent] 작업 분해 (JSON) → 작업 Agent들에게 분배 → [지휘 Agent] 결과 통합
- Routing과 차이: 몇 개 · 어떤 작업을 할지 지휘 Agent가 실행 중에 정함
- 작업 Agent는 서로 독립 → 병렬 실행

실행:  python 04_orchestrator.py
"""
import asyncio

from common import aask, ask, ask_json, show

GOAL = "프로젝트 관리 시스템에 'Task 댓글' 기능을 추가하는 1주일 계획을 세워줘"

# 작업 Agent 명단 · 지휘 Agent는 이 중에서 골라 일을 맡김
WORKERS = {
    "planner": "너는 서비스 기획자다. 화면과 사용자 흐름을 정리한다.",
    "backend": "너는 Node.js 백엔드 개발자다. API 경로 · DB 테이블을 설계한다.",
    "frontend": "너는 React 개발자다. 컴포넌트 · 화면 변경점을 정리한다.",
    "qa": "너는 QA 엔지니어다. 테스트 시나리오를 만든다.",
}


def plan(goal: str) -> list:
    """지휘 Agent 1 · 목표를 작업으로 나누고 담당 Agent 지정"""
    return ask_json(
        "너는 지휘 Agent(테크 리드)다. 목표를 작업 3~4개로 나누고 알맞은 담당에게 맡긴다. "
        f"담당은 {list(WORKERS)} 중에서만 고른다.",
        f"목표: {goal}\n"
        '형식: [{"worker": "담당", "task": "구체적인 지시 1~2문장"}]',
    )


async def run_workers(jobs: list) -> list:
    """작업 Agent들 · 각자 받은 지시만 수행 (동시에)"""
    return await asyncio.gather(
        *[aask(WORKERS[j["worker"]], j["task"] + "\n5줄 이내로.") for j in jobs]
    )


def synthesize(goal: str, jobs: list, outputs: list) -> str:
    """지휘 Agent 2 · 작업 결과를 모아 하나의 계획으로"""
    report = "\n\n".join(
        f"[{j['worker']}] {j['task']}\n{o}" for j, o in zip(jobs, outputs)
    )
    return ask(
        "너는 지휘 Agent(테크 리드)다. 작업 결과를 합쳐 요일별(월~금) 한 줄씩 계획으로 정리한다. 마지막에 충돌 · 빠진 부분을 2줄 이내로 표시한다.",
        f"목표: {goal}\n\n{report}",
    )


async def main():
    jobs = plan(GOAL)
    jobs = [j for j in jobs if j.get("worker") in WORKERS]  # 명단에 없는 담당은 제외
    show("지휘 Agent · 작업 분해", jobs)

    outputs = await run_workers(jobs)
    for j, o in zip(jobs, outputs):
        show(f"작업 Agent [{j['worker']}]", o)

    show("지휘 Agent · 최종 통합", synthesize(GOAL, jobs, outputs))


if __name__ == "__main__":
    asyncio.run(main())
