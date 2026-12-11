"""API 방식: 같은 0~3점 판정을 3번 독립 호출해 평균낸다(판정 흔들림 감소). 산출은 *_sc_* 파일만.
최종 실험: 후보 = 합치기 상위 10 ∪ TF-IDF 상위 20 ∪ 약관 용어 질문의 벡터·BM25 상위 10.
정렬 = 후보 전체를 0~3점 채점(문항당 1회) -> 상위 5개를 원래·뒤집은 순서로 순위 매겨 합치기(문항당 2회).
산출: rw_template.json (제출 형식), raw_rw_template.json
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/rewrite/final_rewrite.py
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
RAG = EVAL.parent
V2 = RAG / "contest_rag_v2"
sys.path.insert(0, str(V2))
sys.path.insert(0, str(EVAL / "llm"))
sys.stdout.reconfigure(encoding="utf-8")

import anthropic
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

import contest_rag_v2 as V
import llm_hdr as L
import llm_hdr_pool40 as P
import llm_hdr_posmerge as M
import llm_hdr_pointwise as PW
import llm_hdr_top5rank as T5

V.CHUNKS = V2 / "rerank/v3/chunks_v3.jsonl"
V.DB_DIR = V2 / "rerank/v3/chroma_db_v3"

MERGED_TOP = 10
TFIDF_TOP = 20
RW_TOP = 10
TOPN = 5
N_SAMPLES = 3


def main() -> None:
    V.indexes()
    tmpl = json.loads((RAG / "submission_template.json").read_text(encoding="utf-8"))["results"]
    qtext = {q["id"]: q["question"] for q in tmpl}
    rws = json.loads((HERE / "rewrites.json").read_text(encoding="utf-8"))
    posraw = json.loads((EVAL / "llm/raw_posmerge_template.json").read_text(encoding="utf-8"))

    chunk_ids = list(L.chunks.keys())
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 3), sublinear_tf=True)
    X = vec.fit_transform([L.chunks[c]["text"] for c in chunk_ids])

    def tfidf_top(q, n):
        sims = (vec.transform([q]) @ X.T).toarray()[0]
        return [chunk_ids[i] for i in np.argsort(-sims)[:n]]

    client = anthropic.Anthropic(api_key=L.api_key())

    def run(qid):
        merged = M.merge(posraw[qid]["fwd"], posraw[qid]["rev"])
        rw = rws[qid]
        rwc = V.vector_top(rw, RW_TOP) + V.bm25_top(rw, RW_TOP)
        union = list(dict.fromkeys(merged[:MERGED_TOP] + tfidf_top(qtext[qid], TFIDF_TOP) + rwc))
        runs = [PW.score_call(client, qtext[qid], union)[0] for _ in range(N_SAMPLES)]
        scores = {c: sum(r.get(c, 0) for r in runs) / N_SAMPLES for c in union}
        pos = {c: i for i, c in enumerate(merged)}
        ordered = sorted(union, key=lambda c: (-scores.get(c, 0), pos.get(c, 999)))
        top = ordered[:TOPN]
        fwd = T5.rank_call(client, qtext[qid], top) if len(top) >= 2 else top
        rev = T5.rank_call(client, qtext[qid], list(reversed(top))) if len(top) >= 2 else top
        score = {}
        for lst in (fwd, rev):
            for p, c in enumerate(lst, 1):
                score[c] = score.get(c, 0) + 1 / (60 + p)
        top_sorted = sorted(top, key=lambda c: (-score.get(c, 0), top.index(c)))
        final = top_sorted + ordered[TOPN:]
        rest = [c for c in merged if c not in final]
        info = P.cache30[qid]
        pool = P.rrf_pool30(qid)
        rest += sorted([c for c in pool if c not in final and c not in rest], key=lambda c: -info[c]["mm"])
        return qid, final + rest, scores

    with ThreadPoolExecutor(max_workers=4) as ex:
        outs = list(ex.map(run, list(qtext)))

    results, raw = [], {}
    for qid, order, scores in outs:
        results.append({"id": qid, "question": qtext[qid], "contexts": PW.build(order)})
        raw[qid] = {"scores": {str(c): s for c, s in scores.items()}}
    (HERE / "rw_sc_template.json").write_text(json.dumps({"results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / "raw_rw_sc_template.json").write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")
    print("완료", len(results), flush=True)


if __name__ == "__main__":
    main()
