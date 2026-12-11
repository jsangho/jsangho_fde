"""chunks.jsonl을 임베딩해 Chroma DB(chroma_db/, 컬렉션 'policy')에 저장한다.

- 임베딩: intfloat/multilingual-e5-small (CPU). 문서는 'passage: ' 접두어.
- 거리: 코사인. 메타데이터: page, section, clause.
- 실행 전에 기존 컬렉션을 지우고 새로 만든다.

실행(프로젝트 venv):
    venv/bin/python experiments/week2/RAG_work/search_demo/build_db.py
"""

import json
import sys
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

HERE = Path(__file__).resolve().parent
CHUNKS = HERE.parent / "chunk_compare" / "chunks.jsonl"
DB_DIR = HERE / "chroma_db"
COLLECTION = "policy"
EMBED_MODEL = "intfloat/multilingual-e5-small"


def main() -> None:
    rows = [json.loads(line) for line in CHUNKS.open(encoding="utf-8")]
    model = SentenceTransformer(EMBED_MODEL, device="cpu")

    client = chromadb.PersistentClient(str(DB_DIR))
    try:
        client.delete_collection(COLLECTION)
    except Exception:
        pass
    col = client.create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})

    emb = model.encode(
        ["passage: " + r["text"] for r in rows],
        normalize_embeddings=True,
        batch_size=32,
        show_progress_bar=False,
    ).tolist()
    col.add(
        ids=[r["chunk_id"] for r in rows],
        documents=[r["text"] for r in rows],
        embeddings=emb,
        metadatas=[{"page": r["page"], "section": r["section"], "clause": r["clause"]} for r in rows],
    )
    print(f"저장: {DB_DIR} · 컬렉션 '{COLLECTION}' · 청크 {col.count()}개 · 차원 {len(emb[0])}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
