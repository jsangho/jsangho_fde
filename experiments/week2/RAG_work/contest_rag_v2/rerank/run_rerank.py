"""v2 파이프라인에 리랭커(dragonkue/bge-reranker-v2-m3-ko)를 켜서 제출 파일을 만든다.

기존 submission.json, results_v2.json은 건드리지 않는다. 결과는 이 폴더에 따로 쓴다.
실행: venv/bin/python experiments/week2/RAG_work/contest_rag_v2/rerank/run_rerank.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.stdout.reconfigure(encoding="utf-8")

import contest_rag_v2 as V

V.USE_RERANK = True
V.RESULTS = HERE / "results_rerank.json"
V.SUBMISSION = HERE / "submission_rerank.json"
V.CHECK_HTML = HERE / "submit_check_rerank.html"

if __name__ == "__main__":
    chunks = V.load_chunks()
    print(f"청크 {len(chunks)}개 · 리랭커 켬", flush=True)
    V.indexes()
    print("인덱스 준비 완료", flush=True)
    V.run_all()
    V.write_submission(chunks)
    print("완료", flush=True)
