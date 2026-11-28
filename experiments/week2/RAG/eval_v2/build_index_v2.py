"""베이스라인 방식(조 단위 분할 + 200자·40자 겹침, multilingual-e5-small, Chroma 코사인)으로
랜덤 100쪽(sample_pages.json)만 인덱싱한다. 질문과 같은 범위에서 답을 찾기 위한 RAG 인덱스다.

저장: eval_v2/chunks.jsonl, eval_v2/chroma_db (컬렉션 policy).
실행: venv/bin/python experiments/week2/RAG/eval_v2/build_index_v2.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "chunking"))
import chunk_lib as L  # noqa: E402

L.MD_DIR = HERE / "md"  # 100쪽의 Docling Markdown

import chromadb  # noqa: E402
from chromadb.config import Settings  # noqa: E402
from sentence_transformers import SentenceTransformer  # noqa: E402

MODEL_NAME = "intfloat/multilingual-e5-small"
CHUNKS = HERE / "chunks.jsonl"
DB_DIR = HERE / "chroma_db"
COLLECTION = "policy"


def build_chunks(pages: list[int]) -> list[dict]:
    text, offsets = L.load_pages(pages)
    starts = L.article_starts(text)
    bounds = ([0] if not starts or starts[0] > 0 else []) + starts
    records, n = [], 0
    for i, seg_start in enumerate(bounds):
        seg_end = bounds[i + 1] if i + 1 < len(bounds) else len(text)
        seg = text[seg_start:seg_end].strip()
        if not seg:
            continue
        seg_start = text.find(seg, seg_start)
        for ch in L.fixed_chunks(seg):
            abs_chunk = L.Chunk(ch.text, seg_start + ch.start)
            meta = L.metadata_for(text, abs_chunk, offsets)
            n += 1
            records.append({"chunk_id": f"c{n:04d}", "text": ch.text,
                            "page": meta["page"], "section": meta["section"], "clause": meta["clause"]})
    return records


def main() -> None:
    pages = json.loads((HERE / "sample_pages.json").read_text(encoding="utf-8"))["pages"]
    rows = build_chunks(pages)
    CHUNKS.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"100쪽 청크 {len(rows)}개 -> {CHUNKS}; 청크가 있는 쪽 {len({r['page'] for r in rows})}개")

    model = SentenceTransformer(MODEL_NAME, device="cpu")
    emb = model.encode(["passage: " + r["text"] for r in rows], batch_size=32,
                       normalize_embeddings=True, show_progress_bar=False)
    client = chromadb.PersistentClient(path=str(DB_DIR), settings=Settings(anonymized_telemetry=False))
    if COLLECTION in [c.name for c in client.list_collections()]:
        client.delete_collection(COLLECTION)
    col = client.create_collection(name=COLLECTION, metadata={"hnsw:space": "cosine"})
    col.add(
        ids=[r["chunk_id"] for r in rows],
        embeddings=emb.tolist(),
        documents=[r["text"] for r in rows],
        metadatas=[{"page": int(r["page"]), "section": r["section"], "clause": r["clause"]} for r in rows],
    )
    print(f"컬렉션 '{COLLECTION}'에 {col.count()}개 저장: {DB_DIR}")


if __name__ == "__main__":
    main()
