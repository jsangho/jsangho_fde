"""캐시된 mmarco 점수로 조합을 비교한다(리랭커는 다시 돌리지 않는다). 평가셋 60문항 기준.

비교 항목: 후보 풀(RRF 상위 20 / 벡터·BM25 합집합), 최종 점수 = mm + a * RRF, 중복 제거 기준, 특약 우선 정렬.
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/tune/grid.py
"""
import itertools
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path.insert(0, str(EVAL))
sys.stdout.reconfigure(encoding="utf-8")
import score as S  # 채점 함수 재사용

RAG = HERE.parents[1]
chunks = {}
for f in [RAG / "contest_rag_v2/rerank/v3/chunks_v3.jsonl"]:
    for line in f.open(encoding="utf-8"):
        r = json.loads(line)
        chunks[r["chunk_id"]] = r
text_special = {r["text"]: r.get("special", "") for r in chunks.values()}
specials = {S.special_core(s) for s in set(text_special.values()) if s}

cache = json.loads((HERE / "mmarco_cache.json").read_text(encoding="utf-8"))
gold = [json.loads(l) for l in (EVAL / "gold.jsonl").open(encoding="utf-8")]
gold = [g for g in gold if g["verified"]]
gold_bi = {g["id"]: S.bigrams(g["evidence"]) for g in gold}


def hit(g, passage):
    pb = S.bigrams(passage)
    gb = gold_bi[g["id"]]
    tot = sum(gb.values())
    if not tot or sum((gb & pb).values()) / tot < S.THRESH:
        return False
    named = [s for s in specials if s and s in S.norm(g["question"])]
    if named and g["special"]:
        return text_special.get(passage, "") == g["special"]
    return True


def rrf_score(info, w_bm):
    s = 0.0
    if info["vec"]:
        s += 1 / (60 + info["vec"])
    if info["bm"]:
        s += w_bm / (60 + info["bm"])
    return s


def pick(qid, pool_mode, alpha, w_bm, dedupe_thr, special_first):
    info = cache[qid]
    cands = list(info.keys())
    if pool_mode == "rrf20":
        ranked_rrf = sorted(cands, key=lambda c: -rrf_score(info[c], w_bm))[:20]
        cands = [c for c in cands if c in ranked_rrf]
    rs = {c: rrf_score(info[c], w_bm) for c in cands}
    final = sorted(cands, key=lambda c: -(info[c]["mm"] + alpha * rs[c]))
    q = next(g for g in gold if g["id"] == qid)
    if special_first:
        hits_sp = {S.special_core(s) for s in specials if s in S.norm(q["question"])}
        final = sorted(final, key=lambda c: 0 if (chunks[c].get("special") and
                                                  S.special_core(chunks[c]["special"]) in hits_sp) else 1)
    picked = []
    for c in final:
        t = chunks[c]["text"]
        bt = S.bigrams(t)
        if any(sum((bt & S.bigrams(p)).values()) / max(1, sum(bt.values())) >= dedupe_thr for p in picked):
            continue
        picked.append(t)
        if len(picked) == 5:
            break
    return picked


def evaluate(**kw):
    rr = h1 = h5 = 0.0
    for g in gold:
        ctxs = pick(g["id"], **kw)
        rank = next((i + 1 for i, c in enumerate(ctxs) if hit(g, c)), None)
        if rank:
            rr += 1 / rank
            h5 += 1
            h1 += rank == 1
    n = len(gold)
    return rr / n, h1 / n, h5 / n


if __name__ == "__main__":
    grid = itertools.product(["union", "rrf20"], [0.0, 0.5, 1.0], [1.0, 2.0], [0.8, 0.5], [False, True])
    rows = []
    for pool, alpha, w_bm, thr, sp in grid:
        mrr, h1, h5 = evaluate(pool_mode=pool, alpha=alpha, w_bm=w_bm, dedupe_thr=thr, special_first=sp)
        rows.append((mrr, h1, h5, dict(pool=pool, alpha=alpha, w_bm=w_bm, thr=thr, special=sp)))
    rows.sort(key=lambda r: (-r[0], -r[2], -r[1]))
    for mrr, h1, h5, cfg in rows[:12]:
        print(f"MRR@5={mrr:.4f} Hit@1={h1:.4f} Hit@5={h5:.4f} {cfg}")
    print("...기본(union, a=0, w=1, thr=0.8, special=False):",
          [f"{x:.4f}" for x in evaluate(pool_mode="union", alpha=0.0, w_bm=1.0, dedupe_thr=0.8, special_first=False)])
