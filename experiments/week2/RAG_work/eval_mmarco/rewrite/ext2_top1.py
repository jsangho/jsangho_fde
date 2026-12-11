"""평가셋 2에서 1위 적중률을 잰다(정답 chunk가 라벨이므로 파이프라인과 독립).

후보(평가셋 2 질문별): 원래 질문의 벡터+BM25 RRF 상위 10 ∪ TF-IDF 상위 20 ∪ 약관 용어 질문의 벡터·BM25 상위 10.
정렬(현재 방식): 후보 전체 0~3점 채점 -> 상위 5 원래·뒤집은 순서 합치기.
산출: ext2_top1_{tag}.json (질문별 1위 적중 여부와 채점 원문), 콘솔에 MRR@5, Hit@1, Hit@5.
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/rewrite/ext2_top1.py
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
RAG = EVAL.parent
V2 = RAG / "contest_rag_v2"
sys.path.insert(0, str(V2))
sys.path.insert(0, str(EVAL / "llm"))
sys.path.insert(0, str(EVAL))
sys.stdout.reconfigure(encoding="utf-8")

import anthropic
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

import contest_rag_v2 as V
import llm_hdr as L
import llm_hdr_pointwise as PW
import llm_hdr_top5rank as T5
import score

V.CHUNKS = V2 / "rerank/v3/chunks_v3.jsonl"
V.DB_DIR = V2 / "rerank/v3/chroma_db_v3"


def rrf_top(lists, n):
    s = {}
    for lst in lists:
        for r, c in enumerate(lst, 1):
            s[c] = s.get(c, 0) + 1 / (60 + r)
    return sorted(s, key=lambda c: -s[c])[:n]


def main() -> None:
    V.indexes()
    ext2 = [g for g in map(json.loads, (EVAL / "ext2/ext2.jsonl").open(encoding="utf-8")) if g["verified"]]
    rws = json.loads((HERE / "rewrites.json").read_text(encoding="utf-8"))
    chunk_ids = list(L.chunks.keys())
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 3), sublinear_tf=True)
    X = vec.fit_transform([L.chunks[c]["text"] for c in chunk_ids])

    def tfidf_top(q, n):
        sims = (vec.transform([q]) @ X.T).toarray()[0]
        return [chunk_ids[i] for i in np.argsort(-sims)[:n]]

    client = anthropic.Anthropic(api_key=L.api_key())

    def run(g):
        q = g["question"]
        rw = rws["e_" + g["id"]]
        base = rrf_top([V.vector_top(q, 40), V.bm25_top(q, 40)], 10)
        rwc = V.vector_top(rw, 10) + V.bm25_top(rw, 10)
        union = list(dict.fromkeys(base + tfidf_top(q, 20) + rwc))
        scores, _ = PW.score_call(client, q, union)
        pos = {c: i for i, c in enumerate(base)}
        ordered = sorted(union, key=lambda c: (-scores.get(c, 0), pos.get(c, 999)))
        top = ordered[:5]
        fwd = T5.rank_call(client, q, top)
        rev = T5.rank_call(client, q, list(reversed(top)))
        sc = {}
        for lst in (fwd, rev):
            for p, c in enumerate(lst, 1):
                sc[c] = sc.get(c, 0) + 1 / (60 + p)
        final = sorted(top, key=lambda c: (-sc.get(c, 0), top.index(c))) + ordered[5:]
        return g, final, scores

    with ThreadPoolExecutor(max_workers=4) as ex:
        outs = list(ex.map(run, ext2))

    def hit(g, c):
        return score.bigrams(g["evidence"]) and (
            sum((score.bigrams(g["evidence"]) & score.bigrams(L.chunks[c]["text"])).values())
            / max(1, sum(score.bigrams(g["evidence"]).values())) >= 0.7)

    n = len(outs)
    h1 = h5 = mrr = 0.0
    rows = []
    for g, final, scores in outs:
        rank = next((i + 1 for i, c in enumerate(final[:5]) if hit(g, c)), None)
        if rank:
            mrr += 1 / rank
            h5 += 1
            h1 += rank == 1
        rows.append({"id": g["id"], "rank": rank, "top_scores": {str(c): scores.get(c) for c in final[:5]}})
    print(f"ext2 n={n} MRR@5={mrr / n:.4f} Hit@1={h1 / n:.4f} Hit@5={h5 / n:.4f}", flush=True)
    (HERE / "ext2_top1_base.json").write_text(json.dumps({"n": n, "mrr": mrr / n, "hit1": h1 / n, "hit5": h5 / n, "rows": rows},
                                                         ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
