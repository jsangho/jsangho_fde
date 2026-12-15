"""4강 실습 02 · Parallel (병렬 실행)

같은 요구사항 → 프론트 · 백엔드 · QA Agent가 동시에 검토 → [정리 Agent]가 합침
- 서로 결과를 기다릴 필요 없는 일은 동시에 (asyncio.gather)
- 순차 실행과 소요 시간 비교

실행:  python 03_parallel.py
"""
import asyncio
import time

from common import aask, ask, show

REQUIREMENT = "칸반에서 마감일이 다가오는 Task를 담당자에게 알려주는 기능"

REVIEWERS = {
    "프론트": "너는 React 프론트엔드 개발자다. 화면 · 컴포넌트 관점에서 검토 의견 3줄.",
    "백엔드": "너는 Node.js 백엔드 개발자다. API · DB · 스케줄러 관점에서 검토 의견 3줄.",
    "QA": "너는 QA 엔지니어다. 테스트할 경우 · 놓치기 쉬운 예외 상황 3줄.",
}


async def review_parallel() -> dict:
    """3명 동시에 요청 → 가장 느린 1명만큼만 걸림"""
    results = await asyncio.gather(
        *[aask(role, f"요구사항 검토: {REQUIREMENT}") for role in REVIEWERS.values()]
    )
    return dict(zip(REVIEWERS, results))


async def review_sequential() -> dict:
    """비교용 · 1명씩 차례로 → 3명 시간의 합"""
    results = {}
    for name, role in REVIEWERS.items():
        results[name] = await aask(role, f"요구사항 검토: {REQUIREMENT}")
    return results


async def main():
    t0 = time.perf_counter()
    await review_sequential()
    seq = time.perf_counter() - t0

    t0 = time.perf_counter()
    reviews = await review_parallel()
    par = time.perf_counter() - t0

    for name, text in reviews.items():
        show(f"{name} Agent 검토", text)

    # 합치기 · 정리 Agent가 세 의견을 하나로
    merged = ask(
        "너는 테크 리드다. 여러 검토 의견을 중복 없이 합쳐 '결정할 것 3개'로 정리한다.",
        "\n\n".join(f"[{n}]\n{t}" for n, t in reviews.items()),
    )
    show("정리 Agent · 통합 결과", merged)

    print(f"\n⏱  순차 {seq:.1f}초  vs  병렬 {par:.1f}초  ({seq / par:.1f}배 빠름)")


if __name__ == "__main__":
    asyncio.run(main())
