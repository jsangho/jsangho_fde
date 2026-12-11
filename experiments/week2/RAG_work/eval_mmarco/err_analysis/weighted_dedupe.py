"""중복 제거 개선 시험 (API 없음).

- 비교 대상: 대회 제출 버전(nd_0.5_rw_template, 겹침 2-gram 비율 0.5, 조용히 뒤로 밀기 방식)과 기준(rw_template).
- 개선: 겹침을 셀 때 흔한 2-gram의 가중치를 낮춘다(가중치 = log(청크 수 / 그 2-gram이 나온 청크 수)).
  약관 공통 표현(보험기간, 계약 등)이 겹쳐도 중복으로 보지 않게 한다.
- 방식은 대회 제출 버전과 같다: 앞선 passage와 겹침이 임계값 이상이면 뒤로 민다. 상위 5개 안에서만 바뀐다.
- 두 평가셋에서 임계값을 바꿔 가며 채점한다: 216문항(gold_combined), 어려운 평가셋(hard3, 126문항).

실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/err_analysis/weighted_dedupe.py
"""
import json
import math
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path.insert(0, str(EVAL))
sys.path.insert(0, str(EVAL / "llm"))
sys.stdout.reconfigure(encoding="utf-8")
import score as S
import llm_hdr as L

# 2-gram 가중치: 청크 문서 빈도 기준 log(N/df)
N = len(L.chunks)
df = Counter()
for c in L.chunks.values():
    df.update(set(S.bigrams(c["text"]).keys()))
IDF = {g: math.log(N / d) for g, d in df.items()}


def wbigrams(text):
    return {g: n * IDF.get(g, math.log(N)) for g, n in S.bigrams(text).items()}


def wratio(a_w, b_w):
    """a의 가중 2-gram 중 b에도 있는 비율."""
    tot = sum(a_w.values())
    if not tot:
        return 0.0
    shared = sum(min(v, b_w.get(g, 0)) for g, v in a_w.items())
    return shared / tot


def demote(contexts, thr):
    """앞에서부터 보며, 앞선 유지 passage와 겹치면 뒤로 민다(대회 버전과 같은 동작)."""
    keep, back = [], []
    for t in contexts:
        tw = wbigrams(t)
        if any(wratio(tw, wbigrams(k)) >= thr for k in keep):
            back.append(t)
        else:
            keep.append(t)
    return (keep + back)[:5]


def main() -> None:
    sets = {
        "gold216": (json.loads((EVAL / "rewrite/rw_template.json").read_text(encoding="utf-8"))["results"],
                    EVAL / "gold_combined.jsonl"),
        "hard126": (json.loads((EVAL / "hard3/sub_rwfull.json").read_text(encoding="utf-8"))["results"],
                    EVAL / "hard3/hard_gold.jsonl"),
    }
    variants = {"base": None, "demote_plain_0.5": ("plain", 0.5), "demote_w0.3": ("w", 0.3),
                "demote_w0.5": ("w", 0.5), "demote_w0.7": ("w", 0.7), "demote_w0.9": ("w", 0.9)}
    for set_name, (rows, gold_path) in sets.items():
        for vname, spec in variants.items():
            out = []
            for r in rows:
                ctx = r["contexts"]
                if spec is None:
                    new = ctx[:5]
                elif spec[0] == "plain":
                    new = demote_plain(ctx, spec[1])
                else:
                    new = demote(ctx, spec[1])
                out.append({"id": r["id"], "question": r["question"], "contexts": new})
            p = HERE / f"wd_{set_name}_{vname}.json"
            p.write_text(json.dumps({"results": out}, ensure_ascii=False, indent=1), encoding="utf-8")
            subprocess.run([sys.executable, str(EVAL / "score.py"), str(p)],
                           env={**os.environ, "GOLD": str(gold_path)}, check=True)


def demote_plain(contexts, thr):
    """대회 제출 버전과 같은 계산(가중치 없는 2-gram 비율)으로 뒤로 민다."""
    keep, back = [], []
    for t in contexts:
        b = S.bigrams(t)
        tot = sum(b.values())
        if any(tot and sum((b & S.bigrams(k)).values()) / tot >= thr for k in keep):
            back.append(t)
        else:
            keep.append(t)
    return (keep + back)[:5]


if __name__ == "__main__":
    main()
