"""채점 정답을 Sonnet 5.5가 승인된 v5 루브릭으로 다시 판정하고, 정답·Haiku 예측·Sonnet 판정의 과반수를 낸다.

사용: CLAUDE_MODEL_WORK=claude-sonnet-5-5 venv/bin/python experiments/week1/llm_work/eval/gen/judge_score_sonnet.py
- 입력: eval/scoring_tiered200.jsonl (정답), eval/runs_score/20261124-142302_tiered200_score_v5/predictions.csv (Haiku 예측)
- 출력: eval/results/score_judge_sonnet.jsonl
- AI 판정이다. 사람 검토가 아니다.
"""

import csv
import collections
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
sys.path.insert(0, str(ROOT / "experiments" / "week1"))
load_dotenv(ROOT / ".env")

from llm_work.llm_scoring_plan_v5 import SYSTEM_PROMPT  # noqa: E402

MODEL = os.getenv("CLAUDE_MODEL_WORK", "claude-haiku-5-5")
if MODEL != "claude-sonnet-5-5":
    sys.exit(f"판정 모델은 claude-sonnet-5-5여야 한다 (현재 {MODEL}).")

HAIKU_RUN = EVAL / "runs_score" / "20261124-142302_tiered200_score_v5" / "predictions.csv"


def parse(text: str) -> tuple[int | None, int | None]:
    c = re.search(r"계획\s*완성도\s*[:：]\s*([012])", text)
    r = re.search(r"운영\s*위험\s*[:：]\s*([012])", text)
    return (int(c.group(1)) if c else None, int(r.group(1)) if r else None)


def main() -> None:
    gold = [json.loads(l) for l in (EVAL / "scoring_tiered200.jsonl").read_text(encoding="utf-8").splitlines()]
    haiku = {r["id"]: r for r in csv.DictReader(open(HAIKU_RUN, encoding="utf-8"))}
    client = anthropic.Anthropic(api_key=os.getenv("CLAUDE_API_KEY"))

    rows = []
    for g in gold:
        resp = client.messages.create(
            model=MODEL, max_tokens=3000, system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": g["question"]}],
        )
        text = "".join(b.text for b in resp.content if b.type == "text")
        c, r = parse(text)
        h = haiku.get(g["id"], {})
        rows.append({
            "id": g["id"], "question": g["question"],
            "gold": g["answer"],
            "haiku": {"계획완성도": int(h["pred_계획완성도"]), "운영위험": int(h["pred_운영위험"])} if h else None,
            "sonnet": {"계획완성도": c, "운영위험": r}, "raw": text,
        })

    out = EVAL / "results" / "score_judge_sonnet.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")
    print(f"판정 {len(rows)}건 저장: {out}")


if __name__ == "__main__":
    main()
