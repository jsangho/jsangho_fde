"""최고 파이프라인(rw_template 단계)을 모델을 바꿔 돌린다. 실행 전 환경변수 CLAUDE_MODEL_RAG를 지정한다.
  예: CLAUDE_MODEL_RAG=claude-sonnet-5-5 venv/bin/python .../hard3/sonnet_run.py gold216
      CLAUDE_MODEL_RAG=claude-sonnet-5-5 venv/bin/python .../hard3/sonnet_run.py hard126
모델이 바뀌는 단계: 위치 합치기 순위(posmerge), 0~3점 채점(pointwise), 상위 5 순위(top5rank).
재작성 검색문은 기존 파일(gold216: rewrites.json, hard126: raw_hard.json)을 그대로 쓴다.
산출: sonnet_{set}.json (제출 형식). 채점은 score.py로 따로 한다.
"""
import json
import os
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
import llm_hdr_pool40 as P
import llm_hdr_posmerge as M
import llm_hdr_pointwise as PW

V.CHUNKS = V2 / "rerank/v3/chunks_v3.jsonl"
V.DB_DIR = V2 / "rerank/v3/chroma_db_v3"

which = sys.argv[1]
print("모델:", P.MODEL, "세트:", which, flush=True)
if which == "template":
    # 대회 템플릿 250문항 (제출용). 재작성 검색문은 rewrites.json, 후보 풀은 P.cache30 (템플릿 질문 기준)
    gold = json.loads((RAG / "submission_template.json").read_text(encoding="utf-8"))["results"]
    gold = [{"id": t["id"], "question": t["question"]} for t in gold]
    rws = json.loads((EVAL / "rewrite/rewrites.json").read_text(encoding="utf-8"))
    rw = {g["id"]: rws[g["id"]] for g in gold}
    cache = P.cache30
    pool_of = P.rrf_pool30
elif which == "gold216":
    gold = [json.loads(l) for l in (EVAL / "gold_combined.jsonl").open(encoding="utf-8") if json.loads(l).get("verified", True)]
    rws = json.loads((EVAL / "rewrite/rewrites.json").read_text(encoding="utf-8"))
    rw = {g["id"]: rws[g["id"]] for g in gold}
    cache = P.cache30  # 템플릿 질문 전체 후보 (gold 질문은 템플릿 id의 부분집합)
    pool_of = P.rrf_pool30
elif which == "hard126":
    gold = [json.loads(l) for l in (HERE / "hard_gold.jsonl").open(encoding="utf-8")]
    rw = {q: v["rw"] for q, v in json.loads((HERE / "raw_hard.json").read_text(encoding="utf-8")).items()}
    cache = json.loads((HERE / "mmarco_hard_k40.json").read_text(encoding="utf-8"))

    def pool_of(qid):
        info = cache[qid]
        vec = sorted([c for c in info if info[c]["vec"]], key=lambda c: info[c]["vec"])
        bm = sorted([c for c in info if info[c]["bm"]], key=lambda c: info[c]["bm"])
        sc = {}
        for lst in (vec, bm):
            for r, c in enumerate(lst, 1):
                sc[c] = sc.get(c, 0) + 1 / (60 + r)
        return sorted(sc, key=lambda c: -sc[c])[:40]
else:
    raise SystemExit("세트는 gold216 또는 hard126")

qtext = {g["id"]: g["question"] for g in gold}
client = anthropic.Anthropic(api_key=L.api_key())
chunk_ids = list(L.chunks.keys())
tf = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 3), sublinear_tf=True)
X = tf.fit_transform([L.chunks[c]["text"] for c in chunk_ids])


def tfidf_top(q, n):
    sims = (tf.transform([q]) @ X.T).toarray()[0]
    return [chunk_ids[i] for i in np.argsort(-sims)[:n]]


def run(g):
    qid, q = g["id"], g["question"]
    pool = pool_of(qid)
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


with ThreadPoolExecutor(max_workers=4) as ex:
    outs = dict(ex.map(run, gold))
rows = [{"id": g["id"], "question": g["question"], "contexts": build(outs[g["id"]])} for g in gold]
out = HERE / f"sonnet_{which}.json"
out.write_text(json.dumps({"results": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
print("완료", out, flush=True)
