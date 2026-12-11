"""판정 프롬프트 실험 평가 (API 없음). raw_ev_gold_combined.json과 기준(raw_ptw)을 gold 216문항에서 비교.
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/eval_ev.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
import lex_tiebreak_eval as E
import llm.llm_hdr_posmerge as M  # noqa: F401 (import 확인용)


def evaluate(raw):
    mrr = h1 = h5 = n = 0
    for g in E.gold:
        rec = raw.get(g["id"])
        if not rec:
            continue
        sc = {c: float(v) for c, v in rec["scores"].items() if c in E.chunks}
        base_pos = {c: i for i, c in enumerate(rec.get("order", sc))}
        order = sorted(sc, key=lambda c: (-sc[c], base_pos.get(c, 99)))
        rank = next((i + 1 for i, c in enumerate(order[:5]) if E.hit(g, c)), None)
        n += 1
        if rank:
            mrr += 1 / rank
            h5 += 1
            h1 += rank == 1
    return n, mrr / n, h1 / n, h5 / n


if __name__ == "__main__":
    base = json.loads((HERE / "llm/raw_ptw_gold_combined.json").read_text(encoding="utf-8"))
    ev = json.loads((HERE / "llm/raw_ev_gold_combined.json").read_text(encoding="utf-8"))
    n, m, a, h = evaluate(base)
    print(f"기준(ptw): n={n} MRR@5={m:.4f} Hit@1={a:.4f} Hit@5={h:.4f}")
    n, m, a, h = evaluate(ev)
    print(f"근거 인용(ev): n={n} MRR@5={m:.4f} Hit@1={a:.4f} Hit@5={h:.4f}")
