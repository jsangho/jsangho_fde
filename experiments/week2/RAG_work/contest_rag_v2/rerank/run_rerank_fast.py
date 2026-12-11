"""리랭커 빠른 설정: 후보 10개, 입력 384 토큰. 제출 파일은 별도 이름으로 쓴다.
실행: venv/bin/python experiments/week2/RAG_work/contest_rag_v2/rerank/run_rerank_fast.py
"""
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.stdout.reconfigure(encoding="utf-8")

import contest_rag_v2 as V
from sentence_transformers import CrossEncoder

V.USE_RERANK = True
V.CANDIDATES = 10
V.RESULTS = HERE / "results_rerank_fast.json"
V.SUBMISSION = HERE / "submission_rerank_fast.json"
V.CHECK_HTML = HERE / "submit_check_rerank_fast.html"


@lru_cache(maxsize=1)
def fast_reranker() -> CrossEncoder:
    return CrossEncoder(V.RERANKER, device="cpu", max_length=384)


V.reranker = fast_reranker  # retrieve()가 호출 시점에 V.reranker를 찾으므로 교체가 적용된다

if __name__ == "__main__":
    chunks = V.load_chunks()
    print(f"청크 {len(chunks)}개 · 리랭커 켬 · 후보 10 · 입력 384", flush=True)
    V.indexes()
    print("인덱스 준비 완료", flush=True)
    V.run_all()
    V.write_submission(chunks)
    print("완료", flush=True)
