"""대회 Baseline: pymupdf4llm 파싱(OCR 없음) -> RecursiveCharacterTextSplitter 500자/100자 겹침
-> multilingual-e5-small 임베딩 -> Chroma 벡터 검색 Top-5 -> submission.json.

- 파싱은 쪽 단위로 Markdown을 얻고, 전체 텍스트에서 청크 시작 위치로 쪽 번호를 구한다.
- 질문마다 Top-5 청크 원문을 순위 순서로 contexts에 넣는다.
- 결과: submission.json(제출용), retrieval.json(질문별 Top-5, 쪽 번호, 점수: submit_check.html용).
- DB: contest/db (Chroma 컬렉션 contest_baseline).

실행: venv/bin/python experiments/week2/RAG/contest/baseline.py
"""
from __future__ import annotations

import bisect
import json
import time
from pathlib import Path

import chromadb
import pymupdf4llm
from chromadb.config import Settings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer

HERE = Path(__file__).resolve().parent
PDF = HERE / "data" / "policy.pdf"
TEMPLATE = HERE / "data" / "submission_template.json"
DB_DIR = HERE / "db"
SUBMISSION = HERE / "submission.json"
RETRIEVAL = HERE / "retrieval.json"
MODEL_NAME = "intfloat/multilingual-e5-small"
COLLECTION = "contest_baseline"
CHUNK, OVERLAP, TOP = 500, 100, 5


def load_pages_text() -> tuple[str, list[int], list[int]]:
    """쪽별 Markdown을 이어 붙이고, 각 쪽이 시작하는 위치와 쪽 번호를 돌려준다."""
    pages = pymupdf4llm.to_markdown(str(PDF), page_chunks=True, use_ocr=False)  # OCR 끔
    parts, starts, numbers, pos = [], [], [], 0
    for p in pages:
        body = p["text"].strip()
        starts.append(pos)
        numbers.append(int(p["metadata"]["page_number"]))
        parts.append(body)
        pos += len(body) + 2
    return "\n\n".join(parts), starts, numbers


def main() -> None:
    t0 = time.perf_counter()
    text, starts, numbers = load_pages_text()
    print(f"파싱: {len(numbers)}쪽, {len(text)}자")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK, chunk_overlap=OVERLAP, length_function=len, add_start_index=True)
    docs = splitter.create_documents([text])
    chunks = []
    for i, d in enumerate(docs, start=1):
        s = d.metadata["start_index"]
        page = numbers[max(bisect.bisect_right(starts, s) - 1, 0)]
        chunks.append({"chunk_id": f"c{i:04d}", "text": d.page_content, "page": page})
    print(f"청크: {len(chunks)}개, 최대 {max(len(c['text']) for c in chunks)}자")

    model = SentenceTransformer(MODEL_NAME, device="cpu")
    emb = model.encode(["passage: " + c["text"] for c in chunks], batch_size=32,
                       normalize_embeddings=True, show_progress_bar=False)
    client = chromadb.PersistentClient(path=str(DB_DIR), settings=Settings(anonymized_telemetry=False))
    if COLLECTION in [c.name for c in client.list_collections()]:
        client.delete_collection(COLLECTION)
    col = client.create_collection(name=COLLECTION, metadata={"hnsw:space": "cosine"})
    col.add(ids=[c["chunk_id"] for c in chunks], embeddings=emb.tolist(),
            documents=[c["text"] for c in chunks], metadatas=[{"page": c["page"]} for c in chunks])
    print(f"Chroma 컬렉션 '{COLLECTION}': {col.count()}개 -> {DB_DIR}")

    questions = json.loads(TEMPLATE.read_text(encoding="utf-8"))["results"]
    qemb = model.encode(["query: " + q["question"] for q in questions], batch_size=32,
                        normalize_embeddings=True, show_progress_bar=False)
    by_id = {c["chunk_id"]: c for c in chunks}
    results, detail = [], []
    for q, e in zip(questions, qemb):
        res = col.query(query_embeddings=[e.tolist()], n_results=TOP,
                        include=["documents", "metadatas", "distances"])
        top = []
        for rank, (cid, dist) in enumerate(zip(res["ids"][0], res["distances"][0]), start=1):
            c = by_id[cid]
            top.append({"rank": rank, "chunk_id": cid, "page": c["page"],
                        "score": round(1.0 - float(dist), 4), "text": c["text"]})
        results.append({"id": q["id"], "question": q["question"],
                        "contexts": [t["text"] for t in top]})
        detail.append({"id": q["id"], "question": q["question"], "top": top})

    SUBMISSION.write_text(json.dumps({"results": results}, ensure_ascii=False), encoding="utf-8")
    RETRIEVAL.write_text(json.dumps(detail, ensure_ascii=False), encoding="utf-8")
    print(f"제출 파일: {SUBMISSION} ({len(results)}문항), 소요 {time.perf_counter() - t0:.0f}초")


if __name__ == "__main__":
    main()
