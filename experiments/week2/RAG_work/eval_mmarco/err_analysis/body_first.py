"""본문 조항 우선 시험 (API 없음).

최고 파이프라인의 상위 5개 안에서만 순서를 바꾼다(후보 밖에서 올리지는 않는다).
- 본문: 문장이 '제N조'로 시작하는 청크(조문 본문).
- 표: '|' 구분자가 많은 청크.
- 변형
  body_first : 본문을 앞으로, 나머지는 원래 순서로 뒤에.
  table_last : 표만 뒤로 밀기(본문과 안내문은 원래 순서).
  nonbody_last: 본문이 아닌 청크(표·안내·설명)를 뒤로 밀기.
평가: 216(gold_combined)과 126(hard3) 두 셋, score.py로 채점.
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/err_analysis/body_first.py
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path.insert(0, str(EVAL))
sys.stdout.reconfigure(encoding="utf-8")

BODY = re.compile(r"제\s*\d+\s*조")


def is_body(t):
    return bool(BODY.search(t)) and t.count("|") < 4


def is_table(t):
    return t.count("|") >= 4


def reorder(ctx, mode):
    if mode == "body_first":
        return [t for t in ctx if is_body(t)] + [t for t in ctx if not is_body(t)]
    if mode == "table_last":
        return [t for t in ctx if not is_table(t)] + [t for t in ctx if is_table(t)]
    if mode == "nonbody_last":
        return [t for t in ctx if is_body(t)] + [t for t in ctx if not is_body(t)]
    return ctx


def main():
    sets = {
        "gold216": (EVAL / "rewrite/rw_template.json", EVAL / "gold_combined.jsonl"),
        "hard126": (HERE.parent / "eval_mmarco/hard3/sub_rwfull.json", EVAL / "hard3/hard_gold.jsonl"),
    }
    modes = ["none", "body_first", "table_last"]
    for sname, (src, gold) in sets.items():
        rows = json.loads(Path(src).read_text(encoding="utf-8"))["results"]
        nb = sum(not is_body(c) for r in rows for c in r["contexts"][:5])
        tb = sum(is_table(c) for r in rows for c in r["contexts"][:5])
        print(f"{sname}: 상위5 중 본문 아님 {nb}, 표 {tb} (총 {len(rows) * 5})")
        for m in modes:
            out = [{"id": r["id"], "question": r["question"], "contexts": reorder(r["contexts"][:5], m)} for r in rows]
            p = HERE / f"bf_{sname}_{m}.json"
            p.write_text(json.dumps({"results": out}, ensure_ascii=False, indent=1), encoding="utf-8")
            subprocess.run([sys.executable, str(EVAL / "score.py"), str(p)],
                           env={**os.environ, "GOLD": str(gold)}, check=True)


if __name__ == "__main__":
    main()
