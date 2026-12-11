"""질문을 약관 표현으로 바꿔(Haiku) 검색 후보 재현율을 잰다.

단계
1. rewrite: 대회 템플릿 250문항과 ext2 150문항을 약관 용어 검색문으로 바꾼다. 산출 rewrites.json.
2. recall: ext2(라벨 독립)에서 근거 문장이 후보 안에 있는지 본다.
   - base: 원래 질문의 벡터 Top-40 + BM25 Top-40 (RRF 상위 40, 파이프라인 후보 풀과 같은 신호)
   - base + TF-IDF: 기존 방식(문자 n-gram TF-IDF 상위 20)을 더한 것
   - base + rewrite: 바뀐 질문의 벡터 Top-10 + BM25 Top-10을 더한 것
   - base + rewrite + TF-IDF
   Hit = 후보에 근거 문장을 담은 passage가 있다(bigram 70%).
산출: rewrites.json, recall_ext2.json (단계별 적중 수)
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/rewrite/rewrite_recall.py [rewrite|recall]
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
sys.path.insert(0, str(EVAL))
sys.stdout.reconfigure(encoding="utf-8")

import anthropic
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

import llm_hdr as L
import score

MODEL = "claude-haiku-5-5"
SYSTEM = ("너는 보험 약관 검색어를 만드는 사람이다. 고객의 질문을 약관에 실제로 쓰이는 용어로 바꾼 검색문을 한 문장으로 쓴다. "
          "예: '반으로 깎여 나오나요' -> '감액 기간 및 비율 지급 비율', '얼마까지 받을 수 있나요' -> '보험금 지급 한도'. "
          "답은 JSON 한 개만 출력한다: {\"query\": \"검색문\"}")


def load_sets():
    tmpl = json.loads((RAG / "submission_template.json").read_text(encoding="utf-8"))["results"]
    ext2 = [json.loads(l) for l in (EVAL / "ext2/ext2.jsonl").open(encoding="utf-8")]
    ext2 = [g for g in ext2 if g["verified"]]
    return {q["id"]: q["question"] for q in tmpl}, {g["id"]: g["question"] for g in ext2}, ext2


def do_rewrite():
    qs_t, qs_e, _ = load_sets()
    allq = {**qs_t, **{"e_" + k: v for k, v in qs_e.items()}}
    client = anthropic.Anthropic(api_key=L.api_key())

    def ask(item):
        qid, q = item
        msg = client.messages.create(model=MODEL, max_tokens=400, system=SYSTEM,
                                     messages=[{"role": "user", "content": f"질문: {q}"}])
        text = next((b.text for b in msg.content if b.type == "text"), "")
        m = re.search(r"\{.*\}", text, re.S)
        try:
            rw = str(json.loads(m.group(0)).get("query", "")).strip() if m else ""
        except (json.JSONDecodeError, TypeError):
            rw = ""
        return qid, rw or q

    with ThreadPoolExecutor(max_workers=4) as ex:
        outs = dict(ex.map(ask, list(allq.items())))
    (HERE / "rewrites.json").write_text(json.dumps(outs, ensure_ascii=False, indent=1), encoding="utf-8")
    print("rewrites", len(outs), flush=True)


def do_recall():
    import contest_rag_v2 as V
    V.CHUNKS = V2 / "rerank/v3/chunks_v3.jsonl"
    V.DB_DIR = V2 / "rerank/v3/chroma_db_v3"
    V.indexes()
    qs_t, qs_e, ext2 = load_sets()
    rws = json.loads((HERE / "rewrites.json").read_text(encoding="utf-8"))
    chunk_ids = list(L.chunks.keys())
    texts = [L.chunks[c]["text"] for c in chunk_ids]
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 3), sublinear_tf=True)
    X = vec.fit_transform(texts)

    def rrf_top(lists, n):
        s = {}
        for lst in lists:
            for r, c in enumerate(lst, 1):
                s[c] = s.get(c, 0) + 1 / (60 + r)
        return sorted(s, key=lambda c: -s[c])[:n]

    def tfidf_top(q, n):
        sims = (vec.transform([q]) @ X.T).toarray()[0]
        return [chunk_ids[i] for i in np.argsort(-sims)[:n]]

    counts = {"base": 0, "base_tfidf": 0, "base_rw": 0, "base_rw_tfidf": 0}
    per = {}
    for g in ext2:
        q = g["question"]
        rw = rws["e_" + g["id"]]
        base = rrf_top([V.vector_top(q, 40), V.bm25_top(q, 40)], 40)
        rwc = V.vector_top(rw, 10) + V.bm25_top(rw, 10)
        tf = tfidf_top(q, 20)
        sets = {"base": base, "base_tfidf": base + [c for c in tf if c not in base],
                "base_rw": base + [c for c in rwc if c not in base],
                "base_rw_tfidf": base + [c for c in rwc + tf if c not in base]}
        hits = {}
        for k, cand in sets.items():
            ok = any(score.bigrams(g["evidence"]) and
                     sum((score.bigrams(g["evidence"]) & score.bigrams(L.chunks[c]["text"])).values()) /
                     max(1, sum(score.bigrams(g["evidence"]).values())) >= 0.7 for c in cand)
            hits[k] = bool(ok)
            counts[k] += ok
        per[g["id"]] = {"question": q, "rewrite": rw, **hits}
    n = len(ext2)
    out = {"n": n, "counts": counts, "rate": {k: round(v / n, 4) for k, v in counts.items()}, "per": per}
    (HERE / "recall_ext2.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(out["counts"], out["rate"], flush=True)


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "rewrite"
    if stage == "rewrite":
        do_rewrite()
    else:
        do_recall()
