"""근거 인용 점수 보정 (API 없음): 같은 인용 문장을 가진 후보는 그 그룹의 최고 점수를 함께 받는다.
평가: gold 216문항(로컬). 대회 질문에는 같은 방식으로 제출 파일을 만든다.
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/llm/group_ev.py
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(EVAL))
sys.stdout.reconfigure(encoding="utf-8")
import io, contextlib
import llm_hdr_posmerge as M
import llm_hdr_pointwise as PW
import llm_hdr_pool40 as P
import lex_tiebreak_eval as E  # noqa: 기준 출력 두 줄


def norm(s):
    return re.sub(r"\s+", "", s)


def grouped_scores(raw_text, scores_by_chunk, order):
    m = re.search(r"\{.*\}", raw_text, re.S)
    try:
        items = json.loads(m.group(0))["items"] if m else []
    except (json.JSONDecodeError, KeyError, TypeError):
        return {c: scores_by_chunk.get(c, 0) for c in order}
    quote = {}
    for it in items:
        i = int(it["n"]) - 1
        if 0 <= i < len(order):
            quote[order[i]] = norm(it.get("quote") or "")
    best = {}
    for c, q in quote.items():
        if q:
            best[q] = max(best.get(q, -1), scores_by_chunk.get(c, 0))
    out = {}
    for c in order:
        s = scores_by_chunk.get(c, 0)
        q = quote.get(c, "")
        out[c] = best[q] if q in best else s
    return out


def gold_eval():
    ev = json.loads((HERE / "raw_ev_gold_combined.json").read_text(encoding="utf-8"))
    posraw = json.loads((HERE / "raw_posmerge_gold_combined.json").read_text(encoding="utf-8"))
    mrr = h1 = h5 = n = 0
    for g in E.gold:
        cands = M.merge(posraw[g["id"]]["fwd"], posraw[g["id"]]["rev"])
        order = cands[:10]
        sc = {c: float(v) for c, v in ev[g["id"]]["scores"].items()}
        new = grouped_scores(ev[g["id"]]["text"], sc, order)
        pos = {c: i for i, c in enumerate(cands)}
        ranked = sorted(order, key=lambda c: (-new.get(c, 0), pos[c]))
        rank = next((i + 1 for i, c in enumerate(ranked[:5]) if E.hit(g, c)), None)
        n += 1
        if rank:
            mrr += 1 / rank
            h5 += 1
            h1 += rank == 1
    return n, mrr / n, h1 / n, h5 / n


if __name__ == "__main__":
    print("gold 근거 인용 + 그룹 보정:", "n=%d MRR@5=%.4f Hit@1=%.4f Hit@5=%.4f" % gold_eval())
