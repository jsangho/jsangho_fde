"""전체 단위 중 무작위(seed 고정)로 40개를 골라 단위마다 질문을 만든다(Claude Haiku, claude-haiku-5-5).

정답은 질문을 만든 단위 하나. 출력: eval_all.json (id, question, gold, clause)
"""
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from gen_questions import ask  # noqa: E402

UNITS = HERE / "units_all.jsonl"
OUT = HERE / "eval_all.json"
SAMPLE_UNITS = 40
SEED = 42


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    rows = [json.loads(l) for l in UNITS.open(encoding="utf-8")]
    pool = [r for r in rows if r["clause"] and 150 <= len(r["text"]) <= 6000]
    rng = random.Random(SEED)
    picked = rng.sample(pool, SAMPLE_UNITS)
    out = []
    for u in picked:
        n = 3 if len(u["text"]) > 1500 else 2
        for q in ask(u["text"], n):
            out.append({"id": f"q{len(out) + 1:03d}", "question": q, "gold": [u["chunk_id"]], "clause": u["clause"]})
        print(u["chunk_id"], u["clause"][:25], len(out), flush=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"질문 {len(out)}개 → {OUT} (단위 {len(picked)}개)")


if __name__ == "__main__":
    main()
