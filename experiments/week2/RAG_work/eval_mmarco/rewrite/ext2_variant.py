"""평가셋 2에서 1위 정렬 변형을 비교한다. 실행 인자: base | z10 | top3 | z10top3

- base: 현재 방식(0~3점 채점, 상위 5 원래·뒤집은 순서 합치기)
- z10: 채점을 0~10점으로 바꾼다(동점이 줄어든다). 나머지는 base와 같다.
- top3: 채점은 base, 최종 순위 대상을 상위 3개로 줄인다.
- z10top3: 0~10점 채점 + 상위 3개 최종 순위.

후보와 질문은 ext2_top1.py와 같다(RRF 10 ∪ TF-IDF 20 ∪ 약관 용어 질문 10).
산출: ext2_var_{variant}.json, 콘솔에 MRR@5, Hit@1, Hit@5.
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/rewrite/ext2_variant.py z10top3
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

import contest_rag_v2 as V
import llm_hdr as L
import llm_hdr_pointwise as PW
import llm_hdr_top5rank as T5
import score

V.CHUNKS = V2 / "rerank/v3/chunks_v3.jsonl"
V.DB_DIR = V2 / "rerank/v3/chroma_db_v3"

SYSTEM10 = ("너는 보험 약관 검색 결과를 채점하는 심사관이다. 질문에 대해 각 passage가 근거가 되는지 따로 0~10점으로 매긴다. "
            "10: 질문의 조건(대상, 기간, 금액, 비율, 예외 등)에 직접 답하는 문장이 있고, 질문이 말한 특약·조항과 맞는다. "
            "7: 답 문장이 있지만 일부 조건만 맞는다. "
            "4: 관련 조항이지만 답 문장이 없다. "
            "0~2: 무관하거나 질문과 다른 특약이다. "
            "답은 JSON 한 개만 출력한다: {\"scores\": {\"1\": 점수, \"2\": 점수, ...}}")


def score10(client, qtext, order):
    body = "\n\n".join(f"[{i + 1}] [특약: {L.chunks[c].get('special') or '없음'} / 조항: {L.chunks[c].get('clause') or '없음'}]\n{L.chunks[c]['text']}"
                        for i, c in enumerate(order))
    msg = client.messages.create(model=PW.P.MODEL, max_tokens=4000, system=SYSTEM10,
                                 messages=[{"role": "user", "content": f"질문: {qtext}\n\n후보:\n{body}"}])
    text = next((b.text for b in msg.content if b.type == "text"), "")
    m = re.search(r"\{.*\}", text, re.S)
    scores = {}
    try:
        raw = json.loads(m.group(0))["scores"] if m else {}
        for k, v in raw.items():
            i = int(k) - 1
            if 0 <= i < len(order):
                scores[order[i]] = float(v)
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        scores = {}
    return scores


def rrf_top(lists, n):
    s = {}
    for lst in lists:
        for r, c in enumerate(lst, 1):
            s[c] = s.get(c, 0) + 1 / (60 + r)
    return sorted(s, key=lambda c: -s[c])[:n]


def main() -> None:
    variant = sys.argv[1] if len(sys.argv) > 1 else "base"
    use10 = variant.startswith("z10")
    topn = 3 if variant.endswith("top3") else 5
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
        scores = score10(client, q, union) if use10 else PW.score_call(client, q, union)[0]
        pos = {c: i for i, c in enumerate(base)}
        ordered = sorted(union, key=lambda c: (-scores.get(c, 0), pos.get(c, 999)))
        top = ordered[:topn]
        fwd = T5.rank_call(client, q, top)
        rev = T5.rank_call(client, q, list(reversed(top)))
        sc = {}
        for lst in (fwd, rev):
            for p, c in enumerate(lst, 1):
                sc[c] = sc.get(c, 0) + 1 / (60 + p)
        final = sorted(top, key=lambda c: (-sc.get(c, 0), top.index(c))) + ordered[topn:]
        return g, final, scores

    with ThreadPoolExecutor(max_workers=4) as ex:
        outs = list(ex.map(run, ext2))

    def hit(g, c):
        gb = score.bigrams(g["evidence"])
        return sum((gb & score.bigrams(L.chunks[c]["text"])).values()) / max(1, sum(gb.values())) >= 0.7

    n = len(outs)
    h1 = h5 = mrr = 0.0
    rows = []
    for g, final, scores in outs:
        rank = next((i + 1 for i, c in enumerate(final[:5]) if hit(g, c)), None)
        if rank:
            mrr += 1 / rank
            h5 += 1
            h1 += rank == 1
        rows.append({"id": g["id"], "rank": rank})
    print(f"variant={variant} ext2 n={n} MRR@5={mrr / n:.4f} Hit@1={h1 / n:.4f} Hit@5={h5 / n:.4f}", flush=True)
    (HERE / f"ext2_var_{variant}.json").write_text(json.dumps({"n": n, "mrr": mrr / n, "hit1": h1 / n, "hit5": h5 / n, "rows": rows},
                                                             ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
