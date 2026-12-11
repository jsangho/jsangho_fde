"""어려운 평가셋(hard_gold.jsonl)에 최고 파이프라인(rw_template)을 그대로 돌린다. Haiku만 사용.
단계는 final_rewrite.py와 같고, 입력 데이터만 대회 템플릿 대신 hard 세트로 바꾼다.
1) mmarco 점수: 벡터·BM25 각 Top-40 합집합 (tune/cache_mmarco_k40.py와 같은 방식)
2) 위치 합치기: 후보 Top-40을 원래·뒤집은 순서로 Haiku가 순위 매기고 합침 (llm_hdr_posmerge)
3) 재작성 검색문 (raw_hard.json의 rw). 후보 = 합치기 상위 10 ∪ TF-IDF 20 ∪ 검색문 벡터·BM25 10씩
4) 0~3점 채점 -> 상위 5 원래·뒤집은 순서 합치기 -> 나머지 채우기
산출: sub_rwfull.json (제출 형식), sub_rwfull_nd.json (근접 중복 제거 0.5 적용), mmarco_hard_k40.json
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/hard3/full_rw.py
"""
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
RAG = EVAL.parent
V2 = RAG / "contest_rag_v2"
sys.path.insert(0, str(V2))
sys.path.insert(0, str(EVAL / "llm"))
sys.path.insert(0, str(EVAL))
sys.stdout.reconfigure(encoding="utf-8")

import anthropic
import contest_rag_v2 as V
import llm_hdr as L
import llm_hdr_posmerge as M
import llm_hdr_pointwise as PW
import score as S

V.CHUNKS = V2 / "rerank/v3/chunks_v3.jsonl"
V.DB_DIR = V2 / "rerank/v3/chroma_db_v3"

gold = [json.loads(l) for l in (HERE / "hard_gold.jsonl").open(encoding="utf-8")]
qtext = {g["id"]: g["question"] for g in gold}
rw = {q: v["rw"] for q, v in json.loads((HERE / "raw_hard.json").read_text(encoding="utf-8")).items()}
client = anthropic.Anthropic(api_key=L.api_key())
chunk_ids = list(L.chunks.keys())
tf = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 3), sublinear_tf=True)
X = tf.fit_transform([L.chunks[c]["text"] for c in chunk_ids])


def tfidf_top(q, n):
    sims = (tf.transform([q]) @ X.T).toarray()[0]
    return [chunk_ids[i] for i in np.argsort(-sims)[:n]]


def head(c):
    return " ".join(x for x in [L.chunks[c].get("special"), L.chunks[c].get("clause")] if x)


# 1) mmarco 캐시 (K=40)
cache_path = HERE / "mmarco_hard_k40.json"
if cache_path.exists():
    cache = json.loads(cache_path.read_text(encoding="utf-8"))
else:
    from sentence_transformers import CrossEncoder
    model = CrossEncoder("cross-encoder/mmarco-mMiniLMv2-L12-H384-v1", device="cpu", max_length=512)
    cache = {}
    for g in gold:
        q = g["question"]
        vec = V.vector_top(q, 40)
        bm = V.bm25_top(q, 40)
        ids = list(dict.fromkeys(vec + bm))
        sc = model.predict([(q, head(c) + "\n" + L.chunks[c]["text"]) for c in ids],
                           batch_size=len(ids), show_progress_bar=False)
        cache[g["id"]] = {c: {"vec": vec.index(c) + 1 if c in vec else None,
                              "bm": bm.index(c) + 1 if c in bm else None,
                              "mm": float(s)} for c, s in zip(ids, sc)}
    cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    print("mmarco 완료", flush=True)


def pool40(qid):
    info = cache[qid]
    vec = sorted([c for c in info if info[c]["vec"]], key=lambda c: info[c]["vec"])
    bm = sorted([c for c in info if info[c]["bm"]], key=lambda c: info[c]["bm"])
    sc = {}
    for lst in (vec, bm):
        for r, c in enumerate(lst, 1):
            sc[c] = sc.get(c, 0) + 1 / (60 + r)
    return sorted(sc, key=lambda c: -sc[c])[:40]


def run(g):
    qid, q = g["id"], g["question"]
    pool = pool40(qid)
    fwd, _ = M.rank_call(client, q, pool)
    rev, _ = M.rank_call(client, q, list(reversed(pool)))
    merged = M.merge(fwd, rev)
    r = rw[qid] or q
    rwc = V.vector_top(r, 10) + V.bm25_top(r, 10)
    union = list(dict.fromkeys(merged[:10] + tfidf_top(q, 20) + rwc))
    scores, _ = PW.score_call(client, q, union)
    pos = {c: i for i, c in enumerate(merged)}
    ordered = sorted(union, key=lambda c: (-scores.get(c, 0), pos.get(c, 999)))
    top = ordered[:5]
    f5, _ = M.rank_call(client, q, top)
    r5, _ = M.rank_call(client, q, list(reversed(top)))
    sc = {}
    for lst in (f5, r5):
        for p, c in enumerate(lst, 1):
            sc[c] = sc.get(c, 0) + 1 / (60 + p)
    top_sorted = sorted(top, key=lambda c: (-sc.get(c, 0), top.index(c)))
    final = top_sorted + ordered[5:]
    rest = [c for c in merged if c not in final]
    rest += sorted([c for c in pool if c not in final and c not in rest], key=lambda c: -cache[qid][c]["mm"])
    return qid, final + rest


with ThreadPoolExecutor(max_workers=4) as ex:
    outs = dict(ex.map(run, gold))


def build(order):
    picked, texts = [], set()
    for c in order:
        t = L.chunks[c]["text"]
        if t in texts:
            continue
        texts.add(t)
        picked.append(t)
        if len(picked) == 5:
            break
    return picked


def nd(order, thr=0.5):
    keep = []
    for c in order[:10]:
        t = L.chunks[c]["text"]
        b = S.bigrams(t)
        tot = sum(b.values())
        if any(tot and sum((b & S.bigrams(L.chunks[k]["text"])).values()) / tot >= thr for k in keep):
            continue
        keep.append(c)
        if len(keep) == 5:
            break
    if len(keep) < 5:
        keep += [c for c in order[:10] if c not in keep][:5 - len(keep)]
    return [L.chunks[c]["text"] for c in keep]


a = [{"id": q, "question": qtext[q], "contexts": build(o)} for q, o in outs.items()]
b = [{"id": q, "question": qtext[q], "contexts": nd(o)} for q, o in outs.items()]
pa, pb = HERE / "sub_rwfull.json", HERE / "sub_rwfull_nd.json"
pa.write_text(json.dumps({"results": a}, ensure_ascii=False, indent=1), encoding="utf-8")
pb.write_text(json.dumps({"results": b}, ensure_ascii=False, indent=1), encoding="utf-8")
print("완료", flush=True)
subprocess.run([sys.executable, str(EVAL / "score.py"), str(pa), str(pb)],
               env={**os.environ, "GOLD": str(HERE / "hard_gold.jsonl")}, check=True)
