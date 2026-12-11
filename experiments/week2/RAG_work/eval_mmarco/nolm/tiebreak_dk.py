"""API 없이 하는 실험 두 가지 (gold216, 저장된 캐시만 사용).

A. 동점 깨기를 dragonkue 점수로: LLM 점수가 같은 후보끼리만 dragonkue 점수로 정렬한다 (점수 자체는 바꾸지 않음).
B. 판정 순위 + 위치 합치기 RRF: raw_ptw(판정 점수 순)와 raw_posmerge(앞뒤 순서 위치)를 RRF로 합친다.

실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/nolm/tiebreak_dk.py
"""
import json
from pathlib import Path

import finetune_rerank as F

HERE = Path(__file__).resolve().parent
LLM = HERE.parent / "llm"
ptw = json.loads((LLM / "raw_ptw_gold_combined.json").read_text(encoding="utf-8"))
pm = json.loads((LLM / "raw_posmerge_gold_combined.json").read_text(encoding="utf-8"))
dk = json.loads((HERE / "combo_dk_gold216.json").read_text(encoding="utf-8"))
golds = [g for g in F.gold216 if g["id"] in ptw]


def ptw_order(g):
    sc = ptw[g["id"]]["scores"]
    cs = list(sc.keys())
    return sorted(cs, key=lambda c: (-sc[c], cs.index(c)))


def tiebreak_dk(g):
    sc = ptw[g["id"]]["scores"]
    cs = list(sc.keys())
    return sorted(cs, key=lambda c: (-sc[c], -dk[g["id"]][c], cs.index(c)))


def fused(g, k=60, w_pm=1.0):
    base = ptw_order(g)
    sc = {}
    for r, c in enumerate(base, 1):
        sc[c] = sc.get(c, 0) + 1 / (k + r)
    rec = pm[g["id"]]
    for lst in (rec["fwd"], rec["rev"]):
        for r, c in enumerate(lst, 1):
            if c in sc:
                sc[c] += w_pm / (k + r)
    return sorted(sc, key=lambda c: -sc[c])


res = {
    "ptw 기준": F.eval_order(golds, {g["id"]: ptw_order(g) for g in golds}),
    "A. 동점 깨기 dragonkue": F.eval_order(golds, {g["id"]: tiebreak_dk(g) for g in golds}),
    "B. ptw+posmerge RRF": F.eval_order(golds, {g["id"]: fused(g) for g in golds}),
}
for k_, v in res.items():
    print(k_, v, flush=True)
(HERE / "tiebreak_dk_results.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
