"""어려운 평가셋(hard_gold.jsonl)에 간이 파이프라인을 돌린다 (Haiku만 사용).
후보 = 벡터·BM25 RRF 상위 30 ∪ TF-IDF 상위 20 ∪ 재작성 검색문의 벡터·BM25 상위 10씩.
변형(같은 후보에서 만든 제출 파일):
  rrf      : RRF 순서 상위 5 (LLM 없음, 기준선)
  ptw      : 0~3점 채점 순서 상위 5
  ptw_rank : ptw 상위 5를 원래·뒤집은 순서로 순위 매겨 합침 (최고 파이프라인의 정렬 단계)
  ptw_rank_nd: ptw_rank 결과에 근접 중복 제거(0.5)
산출: hard3/sub_*.json, hard3/raw_hard.json. 채점은 score.py를 GOLD=hard_gold.jsonl로 실행한다.
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/hard3/run_hard.py
"""
import json, re, subprocess, sys, os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
RAG = EVAL.parent
V2 = RAG / "contest_rag_v2"
sys.path.insert(0, str(V2)); sys.path.insert(0, str(EVAL / "llm")); sys.path.insert(0, str(EVAL))
sys.stdout.reconfigure(encoding="utf-8")
import anthropic
import contest_rag_v2 as V
import llm_hdr as L
import llm_hdr_pointwise as PW
import llm_hdr_top5rank as T5
import score as S
V.CHUNKS = V2 / "rerank/v3/chunks_v3.jsonl"
V.DB_DIR = V2 / "rerank/v3/chroma_db_v3"
MODEL = "claude-haiku-5-5"
REWRITE_SYS = ("너는 보험 약관 검색어를 만드는 사람이다. 고객의 질문을 약관에 실제로 쓰이는 용어로 바꾼 검색문을 한 문장으로 쓴다. "
               "예: '반으로 깎여 나오나요' -> '감액 기간 및 비율 지급 비율', '얼마까지 받을 수 있나요' -> '보험금 지급 한도'. "
               "답은 JSON 한 개만 출력한다: {\"query\": \"검색문\"}")

gold = [json.loads(l) for l in (HERE / "hard_gold.jsonl").open(encoding="utf-8")]
qtext = {g["id"]: g["question"] for g in gold}
chunk_ids = list(L.chunks.keys())
tf = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 3), sublinear_tf=True)
X = tf.fit_transform([L.chunks[c]["text"] for c in chunk_ids])

def tfidf_top(q, n):
    sims = (tf.transform([q]) @ X.T).toarray()[0]
    return [chunk_ids[i] for i in np.argsort(-sims)[:n]]

def rrf_top(lists, n):
    sc = {}
    for lst in lists:
        for r, c in enumerate(lst, 1):
            sc[c] = sc.get(c, 0) + 1 / (60 + r)
    return sorted(sc, key=lambda c: -sc[c])[:n]

client = anthropic.Anthropic(api_key=L.api_key())

def rewrite(q):
    msg = client.messages.create(model=MODEL, max_tokens=400, system=REWRITE_SYS, messages=[{"role": "user", "content": f"질문: {q}"}])
    text = next((b.text for b in msg.content if b.type == "text"), "")
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return str(json.loads(m.group(0)).get("query", "")).strip() if m else ""
    except (json.JSONDecodeError, TypeError):
        return ""

def nd_dedupe(order, thr=0.5):
    keep = []
    for c in order[:10]:
        t = L.chunks[c]["text"]
        b = S.bigrams(t); tot = sum(b.values())
        if any(tot and sum((b & S.bigrams(L.chunks[k]["text"])).values()) / tot >= thr for k in keep):
            continue
        keep.append(c)
        if len(keep) == 5:
            break
    if len(keep) < 5:
        keep += [c for c in order[:10] if c not in keep][:5 - len(keep)]
    return keep

def build(order):
    picked, texts = [], set()
    for c in order:
        t = L.chunks[c]["text"]
        if t in texts:
            continue
        texts.add(t); picked.append(t)
        if len(picked) == 5:
            break
    return picked

def run(g):
    qid, q = g["id"], g["question"]
    rw = rewrite(q) or q
    base = V.vector_top(q, 40), V.bm25_top(q, 40)
    rrf = rrf_top(list(base), 30)
    rwc = V.vector_top(rw, 10) + V.bm25_top(rw, 10)
    union = list(dict.fromkeys(rrf + tfidf_top(q, 20) + rwc))
    scores, _ = PW.score_call(client, q, union)
    pos = {c: i for i, c in enumerate(rrf)}
    ptw = sorted(union, key=lambda c: (-scores.get(c, 0), pos.get(c, 999)))
    top = ptw[:5]
    fwd = T5.rank_call(client, q, top)
    rev = T5.rank_call(client, q, list(reversed(top)))
    sc = {}
    for lst in (fwd, rev):
        for p, c in enumerate(lst, 1):
            sc[c] = sc.get(c, 0) + 1 / (60 + p)
    top_sorted = sorted(top, key=lambda c: (-sc.get(c, 0), top.index(c)))
    ptw_rank = top_sorted + ptw[5:]
    return qid, {
        "rrf": rrf, "ptw": ptw, "ptw_rank": ptw_rank,
        "ptw_rank_nd": nd_dedupe(ptw_rank), "rw": rw,
    }

with ThreadPoolExecutor(max_workers=4) as ex:
    outs = list(ex.map(run, gold))
(HERE / "raw_hard.json").write_text(json.dumps({q: {"rw": o["rw"]} for q, o in outs}, ensure_ascii=False, indent=1), encoding="utf-8")
paths = []
for variant in ["rrf", "ptw", "ptw_rank", "ptw_rank_nd"]:
    rows = []
    for g, (q, o) in zip(gold, outs):
        order = o[variant]
        ctx = build(order) if variant != "ptw_rank_nd" else [L.chunks[c]["text"] for c in order]
        rows.append({"id": q, "question": g["question"], "contexts": ctx[:5]})
    p = HERE / f"sub_{variant}.json"
    p.write_text(json.dumps({"results": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    paths.append(str(p))
print("완료", len(paths), flush=True)
subprocess.run([sys.executable, str(EVAL / "score.py"), *paths],
               env={**os.environ, "GOLD": str(HERE / "hard_gold.jsonl")}, check=True)
