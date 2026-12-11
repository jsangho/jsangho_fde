"""특약 이름 가산 (API 없음). 질문에 특약명이 그대로 들어 있으면 그 특약 청크에 점수를 더한다.
기준: rewrite/rw_template.json과 raw_rw_template.json(판정 점수). gold 216 + 대회 250 영향 확인.
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/rider_boost_eval.py
"""
import json, re, sys, io, contextlib
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
import lex_tiebreak_eval as E
import score as S

RW = HERE / "rewrite"
sub = json.loads((RW / "rw_template.json").read_text(encoding="utf-8"))["results"]
raw = json.loads((RW / "raw_rw_template.json").read_text(encoding="utf-8"))
tmpl = {q["id"]: q["question"] for q in json.loads((HERE.parent / "submission_template.json").read_text(encoding="utf-8"))["results"]}
text2id = {v["text"]: k for k, v in E.chunks.items()}
specials = sorted({v.get("special") for v in E.chunks.values() if v.get("special")})


def core(s):  # "크라운치료보장특약A10(무배당, 갱신형)" -> "크라운치료보장특약A10"
    return re.sub(r"\(.*?\)", "", s).strip()


def rider_of(q):
    hits = [s for s in specials if core(s) and core(s) in q]
    return {core(s) for s in hits}


def rerank(r, bonus):
    qid = r["id"]
    q = tmpl[qid]
    riders = rider_of(q)
    if not riders:
        return r
    sc = {c: float(v) for c, v in raw[qid]["scores"].items() if v is not None and c in E.chunks}
    adj = {c: s + (bonus if core(E.chunks[c].get("special") or "") in riders else 0) for c, s in sc.items()}
    order = sorted(adj, key=lambda c: -adj[c])
    ctx = [E.chunks[c]["text"] for c in order][:5]
    return {"id": qid, "question": q, "contexts": ctx}


def gold_score(rows):
    import contextlib as _c
    g = {x["id"]: x for x in rows}
    mrr = h1 = h5 = n = 0
    for x in E.gold:
        r = g.get(x["id"])
        if not r:
            continue
        rk = next((i + 1 for i, t in enumerate(r["contexts"][:5]) if any(E.hit(x, c) for c in [text2id.get(t)] if c)), None)
        n += 1
        if rk:
            mrr += 1 / rk; h5 += 1; h1 += rk == 1
    return n, round(mrr / n, 4), round(h1 / n, 4), round(h5 / n, 4)


if __name__ == "__main__":
    print("rider 질문 수(250):", sum(1 for q in tmpl if rider_of(tmpl[q])))
    print("base gold", gold_score(sub))
    for b in [0.5, 1.0, 3.0]:
        rows = [rerank(r, b) for r in sub]
        changed = sum(1 for a, c in zip(sub, rows) if a["contexts"][0] != c["contexts"][0])
        print(f"bonus {b}: gold", gold_score(rows), "| top1 changed", changed)
