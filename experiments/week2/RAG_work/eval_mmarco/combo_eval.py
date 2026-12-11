"""AI 점수 + 검색 점수 결합 (API 호출 없음, gold_combined 216문항).
- AI 점수: llm/raw_ptw_gold_combined.json (0~3점, 후보 10개)
- 검색 점수: tune/mmarco_cache_k40.json (벡터·BM25 순위, mmarco 점수)
- 결합: final = AI + w * RRF, RRF = 1/(60+vec순위) + 1/(60+bm순위). w를 바꿔 본다.
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/combo_eval.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
import lex_tiebreak_eval as E  # import 시 기준선 두 줄을 출력한다

cache = json.loads((HERE / "tune/mmarco_cache_k40.json").read_text(encoding="utf-8"))


def rrf(qid, c):
    info = cache.get(qid, {}).get(c)
    if not info:
        return 0.0
    s = 0.0
    if info.get("vec"):
        s += 1 / (60 + info["vec"])
    if info.get("bm"):
        s += 1 / (60 + info["bm"])
    return s


def evaluate(w):
    mrr = h1 = h5 = n = 0
    for g in E.gold:
        rec = E.raw.get(g["id"])
        if not rec:
            continue
        sc = {c: float(v) for c, v in rec["scores"].items() if c in E.chunks}
        pos = {c: i for i, c in enumerate(sc)}
        order = sorted(sc, key=lambda c: (-(sc[c] + w * rrf(g["id"], c)), pos[c]))
        rank = next((i + 1 for i, c in enumerate(order[:5]) if E.hit(g, c)), None)
        n += 1
        if rank:
            mrr += 1 / rank
            h5 += 1
            h1 += rank == 1
    return n, mrr / n, h1 / n, h5 / n


if __name__ == "__main__":
    for w in [0, 1, 2, 5, 10, 20, 50, 100]:
        n, m, a, h = evaluate(w)
        print(f"w={w:>4}: n={n} MRR@5={m:.4f} Hit@1={a:.4f} Hit@5={h:.4f}")
