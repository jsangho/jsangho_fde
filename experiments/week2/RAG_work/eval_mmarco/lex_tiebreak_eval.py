"""동점 기준 실험 (API 호출 없음). 점수(0~3)는 그대로 두고 같은 점수일 때의 순서만 바꾼다.
- base: 후보 목록 순서(기존 방식)
- lex: 질문의 글자 2-gram 중 passage에 들어 있는 비율(대회 채점과 같은 2-gram 기준)로 가른다
평가: gold(로컬 정답)에서 MRR@5, Hit@1, Hit@5. hit 기준은 score.py와 같다(2-gram 70%, 특약 일치).
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/lex_tiebreak_eval.py
"""
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAG = HERE.parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
import score as S

gold = [json.loads(l) for l in (HERE / "gold_combined.jsonl").open(encoding="utf-8")]
gold = [g for g in gold if g.get("verified", True)]
text_special = S.load_text_specials()
specials = {S.special_core(s) for s in set(text_special.values()) if s}
raw = json.loads((HERE / "llm/raw_ptw_gold_combined.json").read_text(encoding="utf-8"))
chunks = {}
for line in (RAG / "contest_rag_v2/rerank/v3/chunks_v3.jsonl").open(encoding="utf-8"):
    d = json.loads(line)
    chunks[d["chunk_id"]] = d


def hit(g, cid):
    text = chunks[cid]["text"]
    gb = S.bigrams(g["evidence"])
    total = sum(gb.values())
    cov = sum((gb & S.bigrams(text)).values()) / total if total else 0
    if cov < S.THRESH:
        return False
    named = [s for s in specials if s and s in S.norm(g["question"])]
    if named and g["special"]:
        return text_special.get(text, "") == g["special"]
    return True


def lex(q, cid):
    qb = S.bigrams(q)
    total = sum(qb.values())
    return sum((qb & S.bigrams(chunks[cid]["text"])).values()) / max(1, total)


def evaluate(mode):
    mrr = h1 = h5 = n = 0
    for g in gold:
        rec = raw.get(g["id"])
        if not rec:
            continue
        sc = {c: float(v) for c, v in rec["scores"].items() if c in chunks}
        cands = list(sc)  # 원래 후보 순서
        pos = {c: i for i, c in enumerate(cands)}
        if mode == "base":
            order = sorted(cands, key=lambda c: (-sc[c], pos[c]))
        else:
            order = sorted(cands, key=lambda c: (-sc[c], -lex(g["question"], c), pos[c]))
        top = order[:5]
        rank = next((i + 1 for i, c in enumerate(top) if hit(g, c)), None)
        n += 1
        if rank:
            mrr += 1 / rank
            h5 += 1
            h1 += rank == 1
    return n, mrr / n, h1 / n, h5 / n


for mode in ("base", "lex"):
    n, m, a, b = evaluate(mode)
    print(f"{mode}: n={n} MRR@5={m:.4f} Hit@1={a:.4f} Hit@5={b:.4f}")
