"""실험: 최고 파이프라인(final_rewrite.py)에 KURE-v1 검색 후보를 더한다. 나머지(채점, 순위 합치기)는 그대로.
후보 = 합치기 상위 10 ∪ TF-IDF 상위 20 ∪ 용어 질문의 e5 벡터·BM25 상위 10 ∪ 용어 질문의 KURE 벡터 상위 10.
산출: rw_kure_template.json, raw_rw_kure_template.json
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/rewrite/final_rewrite_kure.py
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(EVAL))
import final_rewrite as F
import llm_hdr as L
import llm_hdr_pool40 as P
import llm_hdr_posmerge as M
import llm_hdr_pointwise as PW
import llm_hdr_top5rank as T5
import anthropic
from sentence_transformers import SentenceTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
import lex_tiebreak_eval as E  # chunks 순서 = retr/emb_kure.npy 행 순서

sys.stdout.reconfigure(encoding="utf-8")
KURE_TOP = 10


def main() -> None:
    RAG = EVAL.parent
    tmpl = json.loads((RAG / "submission_template.json").read_text(encoding="utf-8"))["results"]
    qtext = {q["id"]: q["question"] for q in tmpl}
    rws = json.loads((HERE / "rewrites.json").read_text(encoding="utf-8"))
    posraw = json.loads((EVAL / "llm/raw_posmerge_template.json").read_text(encoding="utf-8"))
    F.V.indexes()

    chunk_ids = list(E.chunks.keys())
    D = np.load(EVAL / "retr/emb_kure.npy")
    kure = SentenceTransformer("nlpai-lab/KURE-v1", device="cpu")
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 3), sublinear_tf=True)
    X = vec.fit_transform([L.chunks[c]["text"] for c in chunk_ids])

    def tfidf_top(q, n):
        sims = (vec.transform([q]) @ X.T).toarray()[0]
        return [chunk_ids[i] for i in np.argsort(-sims)[:n]]

    client = anthropic.Anthropic(api_key=L.api_key())

    def run(qid):
        merged = M.merge(posraw[qid]["fwd"], posraw[qid]["rev"])
        rw = rws[qid]
        rwc = F.V.vector_top(rw, F.RW_TOP) + F.V.bm25_top(rw, F.RW_TOP)
        q = kure.encode([rw], normalize_embeddings=True)[0]
        kure_top = [chunk_ids[i] for i in np.argsort(-(D @ q))[:KURE_TOP]]
        union = list(dict.fromkeys(merged[:F.MERGED_TOP] + tfidf_top(qtext[qid], F.TFIDF_TOP) + rwc + kure_top))
        scores, _ = PW.score_call(client, qtext[qid], union)
        pos = {c: i for i, c in enumerate(merged)}
        ordered = sorted(union, key=lambda c: (-scores.get(c, 0), pos.get(c, 999)))
        top = ordered[:F.TOPN]
        fwd = T5.rank_call(client, qtext[qid], top) if len(top) >= 2 else top
        rev = T5.rank_call(client, qtext[qid], list(reversed(top))) if len(top) >= 2 else top
        score = {}
        for lst in (fwd, rev):
            for p, c in enumerate(lst, 1):
                score[c] = score.get(c, 0) + 1 / (60 + p)
        top_sorted = sorted(top, key=lambda c: (-score.get(c, 0), top.index(c)))
        final = top_sorted + ordered[F.TOPN:]
        rest = [c for c in merged if c not in final]
        info = P.cache30[qid]
        rest += sorted([c for c in P.rrf_pool30(qid) if c not in final and c not in rest], key=lambda c: -info[c]["mm"])
        return qid, final + rest, scores

    with ThreadPoolExecutor(max_workers=4) as ex:
        outs = list(ex.map(run, list(qtext)))
    results, raw = [], {}
    for qid, order, scores in outs:
        results.append({"id": qid, "question": qtext[qid], "contexts": PW.build(order)})
        raw[qid] = {"scores": {str(c): s for c, s in scores.items()}}
    (HERE / "rw_kure_template.json").write_text(json.dumps({"results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / "raw_rw_kure_template.json").write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")
    print("완료", len(results), flush=True)


if __name__ == "__main__":
    main()
