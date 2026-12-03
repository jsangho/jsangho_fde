"""API 없이 하는 짧은 실험: 후보 단계의 재현율(상위 20 안에 정답이 있는 문항 비율)을 e5와 KURE-v1 벡터로 비교한다.

- 리랭커는 돌리지 않는다. 최종 점수가 아니라 후보에 정답이 들어가는지만 본다.
- 기준(e5): 현재 후보 (gold216은 캐시 RRF 상위 20, hard126은 벡터·BM25 RRF 상위 20).
- KURE: KURE 벡터 상위 40 + BM25 상위 40 → RRF 상위 20.
- KURE+e5: 두 벡터 + BM25를 함께 RRF.

실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/nolm/recall_kure.py
"""
import json
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

import finetune_rerank as F
import llm_hdr_pool40 as P
import contest_rag_v2 as V

HERE = Path(__file__).resolve().parent
K = 20
ids = list(F.L.chunks.keys())
texts = [F.text_of(c) for c in ids]

print("KURE 임베딩 중...", len(ids), flush=True)
kure = SentenceTransformer("nlpai-lab/KURE-v1", device="cpu")
kure.max_seq_length = 512
emb = kure.encode(texts, normalize_embeddings=True, batch_size=8, show_progress_bar=False)
print("임베딩 완료", flush=True)


def kure_vec_top(q, n):
    qv = kure.encode([q], normalize_embeddings=True)[0]
    s = emb @ qv
    return [ids[i] for i in np.argsort(-s)[:n]]


def rrf_list(lists, n):
    sc = {}
    for lst in lists:
        for r, c in enumerate(lst, 1):
            sc[c] = sc.get(c, 0) + 1 / (60 + r)
    return sorted(sc, key=lambda c: -sc[c])[:n]


def recall(golds, pools):
    hit = 0
    for g in golds:
        texts_top = [F.L.chunks[c]["text"] for c in pools[g["id"]][:K]]
        if any(F.is_hit(g, t) for t in texts_top):
            hit += 1
    return round(hit / len(golds), 4), len(golds)


pools_e5 = {}
pools_kure = {}
pools_both = {}
for g in F.gold216:
    pools_e5[g["id"]] = P.rrf_pool30(g["id"])[:K]
for g in F.hard126:
    pools_e5[g["id"]] = F.cands(g["question"])
for g in F.gold216 + F.hard126:
    q = g["question"]
    bm = V.bm25_top(q, 40)
    kv = kure_vec_top(q, 40)
    pools_kure[g["id"]] = rrf_list([kv, bm], K)
    ev = V.vector_top(q, 40)
    pools_both[g["id"]] = rrf_list([kv, ev, bm], K)

res = {}
for name, pools in [("e5(현재)", pools_e5), ("KURE+BM25", pools_kure), ("KURE+e5+BM25", pools_both)]:
    res[name] = {"gold216": recall(F.gold216, pools), "hard126": recall(F.hard126, pools)}
    print(name, res[name], flush=True)
(HERE / "recall_kure.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
