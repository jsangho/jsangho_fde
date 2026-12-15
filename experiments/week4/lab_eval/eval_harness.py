"""4강 실습 08 · 평가 하네스 (eval harness)

- 대상 Agent : 프로젝트 관리 서비스(3강 실습 06)의 '요청 분류(라우팅) Agent'를 간단히 재구현
  · 사용자 요청 → 라벨 1개(create_task · update_task · progress · new_tasks · search_docs · other)
  · + 한 줄 처리 계획(reply)
- 정답지   : golden_set.jsonl (요청 · 기대 라벨 · 필수 포함 단어)
- 채점 2가지
  · 코드 채점 : 라벨 일치 + 필수 단어 포함 여부 (공짜 · 빠름 · 항상 같은 결과)
  · LLM 채점 : 루브릭 1~5점 (사람 대신 LLM이 판단 · 비용 발생)
"""
import json
import os
import re
import time

from dotenv import load_dotenv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "week3" / "labs"))
import _llm  # noqa: E402  Claude haiku (OpenRouter 키 만료로 교체)

load_dotenv()

NANO = _llm.MODEL  # 강의: openai/gpt-5.4-nano. 프로젝트 규칙상 haiku만 쓴다
LABELS = ["create_task", "update_task", "progress", "new_tasks", "search_docs", "other"]

# 라우팅 Agent 시스템 프롬프트 (짧은 버전 · 매 요청 동일 → 캐시 유도에도 유리)
ROUTER_PROMPT = """너는 프로젝트 관리 서비스의 요청 분류기다.
사용자 요청을 아래 라벨 중 하나로 분류한다.
- create_task : 새 Task(할 일) 등록
- update_task : 기존 Task 상태 · 진행률 변경
- progress    : 프로젝트 · Task 진행 현황 조회
- new_tasks   : Agent가 새로 등록한 Task(NEW) 조회
- search_docs : 문서 · 회의록 · 명세서 검색
- other       : 위에 해당하지 않음
JSON만 출력: {"label": "...", "reply": "요청 핵심 단어를 넣은 한 줄 처리 계획"}"""

# LLM 채점 루브릭
JUDGE_PROMPT = """너는 분류 Agent의 답을 채점한다. 루브릭(1~5점):
5 = 라벨이 맞고, reply가 요청의 핵심(대상 · 값)을 빠짐없이 담은 실행 가능한 계획
4 = 라벨이 맞고 reply가 대체로 적절하나 일부 정보 누락
3 = 라벨은 맞지만 reply가 모호함
2 = 라벨이 틀렸지만 reply는 요청과 관련 있음
1 = 라벨 · reply 모두 틀림
JSON만 출력: {"score": 1~5 정수, "reason": "한 줄 이유"}"""


def build_model(model: str = NANO, **kw):
    """model 이름은 기록용. 실제 모델은 늘 haiku. kw로 output_config(effort) 등을 넘긴다"""
    return _llm.build_model(**kw)


def parse_json(text: str) -> dict:
    """응답에서 { ... } 부분만 꺼내 JSON으로 읽기 (실패하면 빈 dict)"""
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        return {}


def route(llm, request: str, system_prompt: str = ROUTER_PROMPT) -> dict:
    """대상 Agent 1회 실행 → 라벨 · reply · 원본 응답(msg) · 걸린 시간(초)"""
    t0 = time.perf_counter()
    msg = llm.invoke([("system", system_prompt), ("user", request)])
    out = parse_json(msg.text)
    return {"label": out.get("label", "?"), "reply": out.get("reply", ""),
            "msg": msg, "seconds": time.perf_counter() - t0}


def load_golden(path: str = "golden_set.jsonl") -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def code_grade(item: dict, out: dict) -> tuple[bool, bool]:
    """코드 채점 · (라벨 일치, 필수 단어 모두 포함)"""
    label_ok = out["label"] == item["label"]
    include_ok = all(word in out["reply"] for word in item["must_include"])
    return label_ok, include_ok


def llm_grade(judge, item: dict, out: dict) -> dict:
    """LLM 채점 · 루브릭 1~5점"""
    content = (f"요청: {item['request']}\n기대 라벨: {item['label']}\n"
               f"필수 포함: {item['must_include']}\n"
               f"Agent 답: label={out['label']}, reply={out['reply']}")
    msg = judge.invoke([("system", JUDGE_PROMPT), ("user", content)])
    res = parse_json(msg.text)
    return {"score": int(res.get("score", 0)), "reason": res.get("reason", "")}


def main():
    agent, judge = build_model(NANO), build_model(NANO)
    golden = load_golden()
    rows = []
    for item in golden:
        out = route(agent, item["request"])
        label_ok, include_ok = code_grade(item, out)
        grade = llm_grade(judge, item, out)
        rows.append((item, out, label_ok, include_ok, grade))

    # 결과 표
    print(f"{'#':>2} | {'기대':<11} | {'예측':<11} | 라벨 | 포함 | LLM | 요청")
    print("-" * 90)
    for item, out, label_ok, include_ok, grade in rows:
        print(f"{item['id']:>2} | {item['label']:<11} | {out['label']:<11} | "
              f"{'O' if label_ok else 'X':^4} | {'O' if include_ok else 'X':^4} | "
              f"{grade['score']:^3} | {item['request'][:28]}")

    n = len(rows)
    print("-" * 90)
    print(f"라벨 정확도   : {sum(r[2] for r in rows)}/{n} = {sum(r[2] for r in rows) / n:.0%}")
    print(f"필수 단어 포함: {sum(r[3] for r in rows)}/{n} = {sum(r[3] for r in rows) / n:.0%}")
    print(f"LLM 평균 점수 : {sum(r[4]['score'] for r in rows) / n:.2f} / 5")

    # 틀린 것만 이유 보기 (평가의 목적 = 어디서 틀리는지 찾기)
    print("\n[낮은 점수 · 오분류 사례]")
    for item, out, label_ok, _, grade in rows:
        if not label_ok or grade["score"] <= 3:
            print(f"- #{item['id']} {item['request']}\n  → {out['label']} / {out['reply']}\n"
                  f"  → 채점 {grade['score']}점: {grade['reason']}")


if __name__ == "__main__":
    main()
