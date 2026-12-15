"""4강 실습 08 · 최적화 Before / After

같은 정답지(golden_set.jsonl)로 두 방식을 돌려 정확도 · 시간 · 비용 비교

| 항목       | Baseline (Before)              | 개선 (After)                                  |
|------------|--------------------------------|-----------------------------------------------|
| 프롬프트   | 긴 설명 + 예시 다수            | 짧은 고정 프롬프트 (eval_harness.ROUTER_PROMPT) |
| 모델       | 전부 gpt-5.4-mini              | 분류는 nano · 결과가 이상할 때만 mini 재시도   |
| 호출 방식  | 한 건씩 순서대로               | 병렬 (동시 6건)                                |

채점은 코드 채점만 사용 (라벨 일치 · 필수 단어 포함) → 추가 비용 없음
"""
import time
from concurrent.futures import ThreadPoolExecutor

from eval_harness import LABELS, NANO, build_model, code_grade, load_golden, route
from measure import Meter

MINI = NANO  # 강의: gpt-5.4-mini. 규칙상 haiku 하나뿐이라 모델 대신 effort를 바꾼다
LOW = {"output_config": {"effort": "low"}}  # 분류처럼 쉬운 일은 생각을 줄인다 (haiku 5.5 기본은 medium)

# Baseline 프롬프트 · 설명과 예시를 길게 붙인 흔한 형태
LONG_PROMPT = """당신은 개발 프로젝트 관리 시스템에 탑재된 친절하고 유능한 AI 어시스턴트입니다.
이 시스템에는 프로젝트, Task(할 일), 문서, 사용자, 권한 기능이 있습니다.
프로젝트는 대기 · 진행 · 검토 · 완료 상태를 가지며, Task는 todo · doing · review · done 상태와
담당자, 시작일, 기간, 진행률을 가집니다. Agent가 등록한 Task는 칸반 보드에 NEW 표시가 붙습니다.
문서는 프로젝트별 폴더 트리로 저장되며 회의록, API 명세서, 정책 문서 등이 있습니다.

당신의 임무는 사용자의 요청을 주의 깊게 읽고, 요청의 의도를 정확히 파악하여
아래 분류 중 가장 알맞은 하나를 고르는 것입니다. 신중하게 생각하고 답하십시오.

[분류 설명]
1. create_task : 사용자가 새로운 Task, 할 일, 작업, 업무를 만들거나 등록하거나 추가해 달라고 할 때.
   예) "로그인 API 개발 Task 등록해줘", "디자인 시안 작업 추가해줘", "버그 수정 할 일 만들어줘"
2. update_task : 이미 있는 Task의 상태, 진행률, 담당자 등을 바꿔 달라고 할 때.
   예) "API 문서화 완료 처리해줘", "로그인 Task 진행 중으로 바꿔줘", "진행률 80%로 수정"
3. progress : 프로젝트나 Task의 진행 상황, 진행률, 남은 일, 상태별 개수를 물어볼 때.
   예) "프로젝트 B 얼마나 진행됐어?", "지금 검토 중인 Task 몇 개야?", "전체 현황 알려줘"
4. new_tasks : Agent가 새로 등록한 Task, NEW 표시가 붙은 Task, 새로 들어온 할 일을 물어볼 때.
   예) "새로 생긴 Task 있어?", "Agent가 만든 할 일 보여줘"
5. search_docs : 문서, 회의록, 명세서, 정책, 가이드에서 내용을 찾아 달라고 할 때.
   예) "회의록에서 출시일 찾아줘", "보안 정책 문서 내용 알려줘", "명세서에 로그아웃 API 있어?"
6. other : 위 어느 것에도 해당하지 않는 잡담, 일반 상식, 서비스와 무관한 질문.
   예) "날씨 어때?", "농담 하나 해줘", "주식 추천해줘"

[출력 형식]
반드시 아래 JSON 형식으로만 답하십시오. 다른 설명이나 문장은 절대 붙이지 마십시오.
{"label": "분류 이름", "reply": "요청의 핵심 단어(대상 이름, 값 등)를 그대로 포함한 한 줄 처리 계획"}
reply에는 사용자가 말한 Task 이름, 프로젝트 이름, 숫자 값을 빠뜨리지 말고 넣으십시오."""


def run_baseline(golden):
    """Before · haiku(기본 effort medium) + 긴 프롬프트 + 한 건씩 순서대로"""
    llm, meter, outs = build_model(MINI), Meter(), []
    t0 = time.perf_counter()
    for item in golden:
        out = route(llm, item["request"], LONG_PROMPT)
        meter.add(MINI, out["msg"], out["seconds"], tag=item["request"])
        outs.append(out)
    return outs, meter, time.perf_counter() - t0


def run_improved(golden):
    """After · haiku effort low + 짧은 고정 프롬프트 + 병렬 · 이상한 결과만 기본 effort로 재시도"""
    nano, mini, meter = build_model(NANO, **LOW), build_model(MINI), Meter()  # 개선: effort low, 재시도만 기본 effort

    def one(item):
        out = route(nano, item["request"])            # 쉬운 분류는 nano
        meter.add(NANO, out["msg"], out["seconds"], tag=item["request"])
        if out["label"] not in LABELS:                # 형식이 깨졌을 때만 큰 모델로
            out = route(mini, item["request"])
            meter.add(MINI, out["msg"], out["seconds"], tag="(재시도) " + item["request"])
        return out

    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=6) as pool:   # 병렬 호출
        outs = list(pool.map(one, golden))
    return outs, meter, time.perf_counter() - t0


def score(golden, outs):
    grades = [code_grade(item, out) for item, out in zip(golden, outs)]
    return sum(g[0] for g in grades), sum(g[1] for g in grades)


def main():
    golden = load_golden()
    n = len(golden)
    results = {}
    for name, fn in [("Baseline", run_baseline), ("개선", run_improved)]:
        outs, meter, wall = fn(golden)
        label_ok, include_ok = score(golden, outs)
        results[name] = (label_ok, include_ok, meter.totals(), wall)
        print(f"\n===== {name} · 호출별 기록 =====")
        meter.print_table()

    print("\n===== Before / After =====")
    print(f"{'항목':<16} | {'Baseline':>14} | {'개선':>14} | 변화")
    print("-" * 64)
    (b_lab, b_inc, b, b_wall), (a_lab, a_inc, a, a_wall) = results["Baseline"], results["개선"]
    rows = [
        ("라벨 정확도", f"{b_lab}/{n}", f"{a_lab}/{n}", f"{(a_lab - b_lab) / n:+.0%}p"),
        ("필수 단어 포함", f"{b_inc}/{n}", f"{a_inc}/{n}", f"{(a_inc - b_inc) / n:+.0%}p"),
        ("LLM 호출 수", b["calls"], a["calls"], ""),
        ("입력 토큰 합", b["in"], a["in"], f"{a['in'] / b['in'] - 1:+.0%}"),
        ("출력 토큰 합", b["out"], a["out"], f"{a['out'] / b['out'] - 1:+.0%}"),
        ("전체 소요(초)", f"{b_wall:.2f}", f"{a_wall:.2f}", f"{a_wall / b_wall - 1:+.0%}"),
        ("비용(USD)", f"{b['cost']:.6f}", f"{a['cost']:.6f}", f"{a['cost'] / b['cost'] - 1:+.0%}"),
    ]
    for r in rows:
        print(f"{r[0]:<16} | {str(r[1]):>14} | {str(r[2]):>14} | {r[3]}")


if __name__ == "__main__":
    main()
