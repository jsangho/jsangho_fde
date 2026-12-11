"""검색 단계 비교 (API 없음, 로컬 모델). gold_combined 216문항.
임베딩 모델을 바꿔 벡터 Top-40을 만들고, BM25(kiwi)와 RRF(k=60)로 합친 뒤 MRR@5 / Hit@1 / Hit@5를 잰다.
대상: e5-small(현재), KURE-v1, BGE-m3-ko. 청크 입력은 대회 파이프라인과 같다(머리말 + 본문).
산출: retr/emb_{key}.npy (청크 임베딩 캐시), retr/retr_results.json
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/retr/retr_compare.py [key ...]
"""
import io
import contextlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path.insert(0, str(EVAL))
sys.stdout.reconfigure(encoding="utf-8")
import lex_tiebreak_eval as E  # gold, chunks, hit(g, cid)
from kiwipiepy import Kiwi
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

MODELS = {
    "e5": ("intfloat/multilingual-e5-small", "query: ", "passage: "),
    "kure": ("nlpai-lab/KURE-v1", "", ""),
    "bgem3ko": ("dragonkue/BGE-m3-ko", "", ""),
}
CONTENT = ("NN", "VV", "VA", "SL", "SN", "XR")
kiwi = Kiwi()
ids = list(E.chunks.keys())


def header(c):
    return " ".join(x for x in [c.get("special"), c.get("clause")] if x)


def ctoks(text):
    return [t.form for t in kiwi.tokenize(text) if t.tag.startswith(CONTENT)]


bm = BM25Okapi([ctoks(header(E.chunks[c]) + " " + E.chunks[c]["text"]) for c in ids])


def rrf(lists, k=60):
    s = {}
    for lst in lists:
        for r, c in enumerate(lst, 1):
            s[c] = s.get(c, 0) + 1 / (k + r)
    return sorted(s, key=lambda c: -s[c])


def metrics(rank_lists):
    mrr = h1 = h5 = 0
    n = 0
    for g in E.gold:
        order = rank_lists[g["id"]]
        r = next((i + 1 for i, c in enumerate(order[:5]) if E.hit(g, c)), None)
        n += 1
        if r:
            mrr += 1 / r
            h5 += 1
            h1 += r == 1
    return {"n": n, "MRR@5": round(mrr / n, 4), "Hit@1": round(h1 / n, 4), "Hit@5": round(h5 / n, 4)}


def run(key):
    name, qp, pp = MODELS[key]
    cache = HERE / f"emb_{key}.npy"
    model = SentenceTransformer(name, device="cpu")
    if cache.exists():
        D = np.load(cache)
    else:
        D = model.encode([pp + header(E.chunks[c]) + "\n" + E.chunks[c]["text"] for c in ids],
                         normalize_embeddings=True, batch_size=16, show_progress_bar=False)
        np.save(cache, D)
    qs = {g["id"]: g["question"] for g in E.gold}
    Q = model.encode([qp + qs[g["id"]] for g in E.gold], normalize_embeddings=True, batch_size=16)
    ranks, fused = {}, {}
    for g, q in zip(E.gold, Q):
        sims = D @ q
        vec = [ids[i] for i in np.argsort(-sims)[:40]]
        b = bm.get_scores(ctoks(qs[g["id"]]))
        bml = [ids[i] for i in np.argsort(-b)[:40]]
        ranks[g["id"]] = rrf([vec, bml])[:40]
        ranks[g["id"] + "#vec"] = vec
    return {
        "vec_only": metrics({k: v for k, v in ranks.items() if k.endswith("#vec")} and
                            {g["id"]: ranks[g["id"] + "#vec"] for g in E.gold}),
        "vec+bm25_rrf": metrics({g["id"]: ranks[g["id"]] for g in E.gold}),
    }


if __name__ == "__main__":
    keys = sys.argv[1:] or list(MODELS)
    out_path = HERE / "retr_results.json"
    out = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else {}
    for k in keys:
        out[k] = run(k)
        print(k, out[k], flush=True)
        out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
