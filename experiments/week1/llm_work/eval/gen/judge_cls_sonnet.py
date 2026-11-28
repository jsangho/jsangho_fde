"""분류 정답을 Sonnet 5.5가 라벨 규칙으로 판정해 현재 정답과 비교한다 (AI 판정, 사람 검토 아님).

사용: CLAUDE_MODEL_WORK=claude-sonnet-5-5 venv/bin/python experiments/week1/llm_work/eval/gen/judge_cls_sonnet.py
- 대상: 현재 cls_tiered200.jsonl 의 expert 전체 + 검토 목록에 추가한 clt-091
- 출력: llm_work/eval/results/cls_judge_sonnet.jsonl (문항별), 콘솔에 일치/불일치 요약
"""

import json
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv
import anthropic

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
ROOT = EVAL.parents[3]
load_dotenv(ROOT / ".env")

MODEL = os.getenv("CLAUDE_MODEL_WORK", "claude-haiku-5-5")
if MODEL != "claude-sonnet-5-5":
    sys.exit(f"판정 모델은 claude-sonnet-5-5여야 한다 (현재 {MODEL}). CLAUDE_MODEL_WORK로 지정하라.")

RULES = (HERE / "CLS_LABEL_RULES.md").read_text(encoding="utf-8")
LABELS = ["공연", "체험", "판매"]
EXTRA_IDS = {"clt-091"}

SYSTEM = f"""너는 행사 문의를 세 유형 중 하나로 분류하는 판정자다. 유형은 공연, 체험, 판매 중 하나다.
아래 라벨 규칙을 그대로 적용한다.

{RULES}

출력은 JSON 한 줄만: {{"label": "공연|체험|판매|판정불가", "reason": "한 문장"}}
규칙 3에 해당하면 label을 "판정불가"로 낸다."""


def main() -> None:
    cur = [json.loads(l) for l in (EVAL / "cls_tiered200.jsonl").read_text(encoding="utf-8").splitlines()]
    items = [q for q in cur if q["difficulty"] == "expert" or q["id"] in EXTRA_IDS]
    client = anthropic.Anthropic(api_key=os.getenv("CLAUDE_API_KEY"))

    rows = []
    for q in items:
        resp = client.messages.create(
            model=MODEL, max_tokens=1000, system=SYSTEM,
            messages=[{"role": "user", "content": f"문의: {q['question']}"}],
        )
        text = "".join(b.text for b in resp.content if b.type == "text")
        m = re.search(r"\{.*\}", text, re.S)
        try:
            obj = json.loads(m.group(0))
        except (AttributeError, json.JSONDecodeError):
            obj = {"label": "파싱실패", "reason": text[:200]}
        rows.append({"id": q["id"], "difficulty": q["difficulty"], "question": q["question"],
                     "gold": q["answer"], "judge": obj.get("label"), "reason": obj.get("reason")})

    out = EVAL / "results" / "cls_judge_sonnet.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")

    agree = [r for r in rows if r["judge"] == r["gold"]]
    disagree = [r for r in rows if r["judge"] != r["gold"]]
    print(f"판정 모델 {MODEL} · 대상 {len(rows)}건 · 일치 {len(agree)} · 불일치 {len(disagree)}")
    for r in disagree:
        print(f"  {r['id']} gold={r['gold']} judge={r['judge']} | {r['reason']}")


if __name__ == "__main__":
    main()
