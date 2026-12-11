"""v3 + mmarco의 점수를 한 번만 계산해 저장한다(리랭커 모델은 그대로).

질문마다 벡터 Top-20과 BM25 Top-20의 합집합을 후보로 두고, 각 후보의 mmarco 점수와 두 검색의 순위를 저장한다.
이후 조합(가중치, 중복 제거, 특약 정렬)은 이 캐시로 빠르게 비교한다.
산출: mmarco_cache_k40.json (K=30, 후보 확대 실험용. 기존 mmarco_cache.json은 그대로 둔다)
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/tune/cache_mmarco.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
V2 = HERE.parents[1] / "contest_rag_v2"
sys.path.insert(0, str(V2))
sys.stdout.reconfigure(encoding="utf-8")
import contest_rag_v2 as V
from sentence_transformers import CrossEncoder

V.CHUNKS = V2 / "rerank/v3/chunks_v3.jsonl"
V.DB_DIR = V2 / "rerank/v3/chroma_db_v3"
V.RERANKER = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
TEMPLATE = HERE.parents[1] / "submission_template.json"
K = 40

if __name__ == "__main__":
    model = CrossEncoder(V.RERANKER, device="cpu", max_length=512)
    _, _, _, meta = V.indexes()
    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))["results"]
    out = {}
    for n, q in enumerate(template, 1):
        vec = V.vector_top(q["question"], K)
        bm = V.bm25_top(q["question"], K)
        ids = list(dict.fromkeys(vec + bm))
        scores = model.predict([(q["question"], V.header(meta[c]) + "\n" + meta[c]["text"]) for c in ids],
                               batch_size=len(ids), show_progress_bar=False)
        out[q["id"]] = {c: {"vec": vec.index(c) + 1 if c in vec else None,
                            "bm": bm.index(c) + 1 if c in bm else None,
                            "mm": float(s)} for c, s in zip(ids, scores)}
        if n % 25 == 0:
            print(f"{n}/{len(template)}", flush=True)
    (HERE / "mmarco_cache_k40.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print("완료", flush=True)
