"""1단계: chunks.jsonl을 multilingual-e5-small로 임베딩해 Chroma DB(chroma_db)에 저장.

- 컬렉션: policy, 거리: 코사인
- 메타데이터: page, section, clause
- 문서 접두어 'passage: ' (질문은 search.py에서 'query: ')
- CPU로 실행, 임베딩은 정규화해서 저장

실행: venv/bin/python experiments/week2/RAG/search/build_db.py
"""

from __future__ import annotations

import json
from pathlib import Path

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

HERE = Path(__file__).resolve().parent
CHUNKS = HERE.parent / "chunking" / "chunks.jsonl"
DB_DIR = HERE / "chroma_db"
COLLECTION = "policy"
MODEL_NAME = "intfloat/multilingual-e5-small"
BATCH = 32


def load_chunks() -> list[dict]:
    with CHUNKS.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main() -> None:
    rows = load_chunks()
    print(f"청크 {len(rows)}개 읽음: {CHUNKS}")

    model = SentenceTransformer(MODEL_NAME, device="cpu")
    texts = ["passage: " + r["text"] for r in rows]
    embeddings = model.encode(texts, batch_size=BATCH, normalize_embeddings=True, show_progress_bar=False)
    print(f"임베딩 차원: {embeddings.shape[1]}")

    client = chromadb.PersistentClient(path=str(DB_DIR), settings=Settings(anonymized_telemetry=False))
    existing = [c.name for c in client.list_collections()]
    if COLLECTION in existing:
        client.delete_collection(COLLECTION)  # 다시 만들 때 중복이 없도록 비운다
    col = client.create_collection(name=COLLECTION, metadata={"hnsw:space": "cosine"})

    col.add(
        ids=[r["chunk_id"] for r in rows],
        embeddings=embeddings.tolist(),
        documents=[r["text"] for r in rows],  # 원문을 저장한다(접두어 없이)
        metadatas=[
            {"page": int(r["page"]), "section": r["section"], "clause": r["clause"]}
            for r in rows
        ],
    )
    print(f"컬렉션 '{COLLECTION}'에 {col.count()}개 저장: {DB_DIR}")


if __name__ == "__main__":
    main()
