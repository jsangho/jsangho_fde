"""CLS_LABEL_RULES.md 규칙을 적용해 혼합 문항을 새로 만든다.

규칙: 문의가 실제로 요청하는 대상(섭외·기획 → 공연, 참여 활동 → 체험, 상품 판매 → 판매)이 정답이다.
다른 유형 요소는 배경으로만 쓴다. 요청이 분명하지 않은 문항은 만들지 않는다.

출력: llm_work/eval/cls_mixed_rule.jsonl (difficulty=hard 또는 expert, answer=요청 대상 유형)
"""

import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic
from dotenv import load_dotenv

EVAL_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = EVAL_DIR.parent.parent.parent.parent
load_dotenv(PROJECT_ROOT / ".env")
MODEL = os.getenv("CLAUDE_MODEL_WORK") or "claude-haiku-5-5"  # 프로젝트 규칙

RULE_TEXT = """정답 규칙:
- 문의가 실제로 요청하는 대상이 정답 유형이다.
  · 공연: 섭외, 출연, 무대 구성, 연주·공연 순서 기획을 요청한다.
  · 체험: 참가자가 직접 해 보는 활동, 참여 프로그램, 워크숍 진행을 요청한다.
  · 판매: 상품 판매, 부스 임대, 물품 판매 운영을 요청한다.
- 다른 유형의 요소(부스, 무대 등)는 배경으로만 쓴다. 요청 대상으로 쓰지 않는다.
- 요청이 하나로 분명해야 한다. 두 유형을 똑같이 요청하면 만들지 않는다."""

PAIRS = {
    "공연": ["체험", "판매"],
    "체험": ["공연", "판매"],
    "판매": ["공연", "체험"],
}


def call_json(client, prompt):
    resp = client.messages.create(model=MODEL, max_tokens=4096, messages=[{"role": "user", "content": prompt}])
    text = "".join(b.text for b in resp.content if b.type == "text")
    m = re.search(r"\[.*\]", text, re.S)
    try:
        return json.loads(m.group(0)) if m else []
    except json.JSONDecodeError:
        return []


def job_prompt(target, background, difficulty):
    return (
        "행사 기획사에 들어온 행사 제안 문의를 6개 써 주세요. 실제 제안서처럼 한두 문장씩 씁니다.\n"
        f"정답 유형: {target}\n"
        f"배경으로만 넣을 다른 유형 요소: {background}\n"
        f"난이도: {difficulty} (expert는 배경 요소를 더 자연스럽고 비중 있게 씁니다)\n"
        f"{RULE_TEXT}\n"
        "조건: 유형 이름(공연, 체험, 판매)을 문장에 쓰지 마세요. 장소, 날짜, 인원 중 일부를 넣으세요. "
        "문항마다 다른 행사로 쓰세요. 출력은 JSON 문자열 배열만 쓰세요."
    )


def main():
    client = anthropic.Anthropic(api_key=os.getenv("CLAUDE_API_KEY"))
    jobs = []
    for target, others in PAIRS.items():
        for bg in others:
            for diff in ["hard", "expert"]:
                for _ in range(3):
                    jobs.append((target, bg, diff))

    def run(job):
        target, bg, diff = job
        try:
            items = call_json(client, job_prompt(target, bg, diff))
        except Exception as e:
            print("skip", job, type(e).__name__, file=sys.stderr)
            items = []
        return [(target, diff, s) for s in items if isinstance(s, str) and len(s) > 10]

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = [x for r in pool.map(run, jobs) for x in r]

    seen, rows = set(), []
    for target, diff, text in results:
        key = re.sub(r"\s+", "", text)
        if key in seen or any(w in text for w in ["공연", "체험", "판매"]):
            continue
        seen.add(key)
        rows.append({"question": text, "answer": target, "difficulty": diff})
    for i, r in enumerate(rows, 1):
        r["id"] = f"clm-{i:03d}"
    out = EVAL_DIR / "cls_mixed_rule.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    from collections import Counter
    print("mixed", len(rows), Counter((r["difficulty"], r["answer"]) for r in rows))


if __name__ == "__main__":
    main()
