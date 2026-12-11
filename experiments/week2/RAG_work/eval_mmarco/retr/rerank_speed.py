"""리랭커 비교 (API 없음). 후보 = KURE 벡터 + BM25의 RRF 상위 10. gold 216문항.
모델: mmarco-mMiniLMv2(작음), bge-reranker-v2-m3-ko, bge-reranker-v2-m3.
산출: rerank_results.json (정확도 MRR@5/Hit@1/Hit@5, 질의당 시간)
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/retr/rerank_speed.py [key ...]
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path.insert(0, str(EVAL))
sys.stdout.reconfigure(encoding="utf-8")
import lex_tiebreak_eval as E
import retr_compare as R  # 같은 bm25, rrf, header, ctoks, ids, metrics 사용 (임베딩은 캐시)
from sentence_transformers import CrossEncoder, SentenceTransformer

MODELS = {
    "mmarco": "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",
    "bgev2ko": "dragonkue/bge-reranker-v2-m3-ko",
    "bgev2": "BAAI/bge-reranker-v2-m3",
}
POOL = 10
D = np.load(HERE / "emb_kure.npy")
kure = SentenceTransformer("nlpai-lab/KURE-v1", device="cpu")
qs = {g["id"]: g["question"] for g in E.gold}
Q = kure.encode([qs[g["id"]] for g in E.gold], normalize_embeddings=True, batch_size=16)
pools = {}
for g, q in zip(E.gold, Q):
    vec = [R.ids[i] for i in np.argsort(-(D @ q))[:40]]
    bml = [R.ids[i] for i in np.argsort(-R.bm.get_scores(R.ctoks(qs[g["id"]])))[:40]]
    pools[g["id"]] = R.rrf([vec, bml])[:POOL]
base = R.metrics({k: v for k, v in pools.items()})

out_path = HERE / "rerank_results.json"
out = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else {"base_kure_rrf_top10": base}
for key in (sys.argv[1:] or list(MODELS)):
    m = CrossEncoder(MODELS[key], device="cpu", max_length=512)
    rer = {}
    t0 = time.time()
    for g in E.gold:
        pool = pools[g["id"]]
        s = m.predict([(qs[g["id"]], R.header(E.chunks[c]) + "\n" + E.chunks[c]["text"]) for c in pool],
                      batch_size=16, show_progress_bar=False)
        rer[g["id"]] = [c for c, _ in sorted(zip(pool, s), key=lambda x: -float(x[1]))]
    per_q = (time.time() - t0) / len(E.gold)
    out[key] = {"model": MODELS[key], "metrics": R.metrics(rer), "sec_per_query_top10": round(per_q, 3)}
    print(key, out[key], flush=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print("base", base)
