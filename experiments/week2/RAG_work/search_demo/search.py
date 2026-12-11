"""검색 함수 모음.

- vector_search(query, k): Chroma 컬렉션 'policy'(코사인). 임베딩은 intfloat/multilingual-e5-small, 질문에는 'query: ' 접두어.
  score = 코사인 유사도 = 1 - 코사인 거리 (1에 가까울수록 비슷함).
- bm25_search(query, k): chunks.jsonl로 만든 BM25Okapi 인덱스. 토큰은 kiwipiepy 내용어(명사·동사/형용사 어간·외국어·숫자·어근).
  score = BM25 점수 (0보다 큰 것만 돌려준다).
- hybrid_search(query, k): 벡터 Top-20과 BM25 Top-20을 RRF(k=60)로 합친다. score = RRF 점수.
- retrieve(query, k): hybrid 후보 Top-20을 리랭커(dragonkue/bge-reranker-v2-m3-ko, CPU)로 다시 채점해 k개를 고른다.
  score = 리랭커 점수.

반환 형식은 네 함수 모두 [{"chunk_id", "page", "clause", "text", "score"}, ...].
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import chromadb
from kiwipiepy import Kiwi
from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder, SentenceTransformer

HERE = Path(__file__).resolve().parent
DB_DIR = HERE / "chroma_db"
CHUNKS = HERE.parent / "chunk_compare" / "chunks.jsonl"
COLLECTION = "policy"
EMBED_MODEL = "intfloat/multilingual-e5-small"
RERANKER = "dragonkue/bge-reranker-v2-m3-ko"

CANDIDATES = 20   # 하이브리드에서 각 방식이 내는 후보 수, 리랭커가 채점하는 후보 수
RRF_K = 60
CONTENT_TAGS = ("NN", "VV", "VA", "SL", "SN", "XR")  # 명사, 동사·형용사 어간, 외국어, 숫자, 어근 (조사·어미 제외)


@lru_cache(maxsize=1)
def get_model() -> SentenceTransformer:
    return SentenceTransformer(EMBED_MODEL, device="cpu")


@lru_cache(maxsize=1)
def get_collection():
    return chromadb.PersistentClient(str(DB_DIR)).get_collection(COLLECTION)


@lru_cache(maxsize=1)
def get_kiwi() -> Kiwi:
    return Kiwi()


@lru_cache(maxsize=1)
def get_reranker() -> CrossEncoder:
    return CrossEncoder(RERANKER, device="cpu", max_length=1024)


def content_tokens(text: str) -> list[str]:
    """형태소 분석 후 내용어만 남긴다."""
    return [t.form for t in get_kiwi().tokenize(text) if t.tag.startswith(CONTENT_TAGS)]


@lru_cache(maxsize=1)
def get_bm25():
    """chunks.jsonl 전체로 BM25Okapi 인덱스를 만든다. 반환: (인덱스, chunk_id 목록, 청크 메타)."""
    rows = [json.loads(line) for line in CHUNKS.open(encoding="utf-8")]
    index = BM25Okapi([content_tokens(r["text"]) for r in rows])
    ids = [r["chunk_id"] for r in rows]
    meta = {r["chunk_id"]: {"page": r["page"], "clause": r["clause"], "text": r["text"]} for r in rows}
    return index, ids, meta


def vector_search(query: str, k: int = 5) -> list[dict]:
    """질문 query와 가까운 청크 k개를 가까운 순서로 돌려준다."""
    vec = get_model().encode(["query: " + query], normalize_embeddings=True).tolist()
    res = get_collection().query(
        query_embeddings=vec,
        n_results=k,
        include=["documents", "metadatas", "distances"],
    )
    out = []
    for cid, doc, meta, dist in zip(res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]):
        out.append({
            "chunk_id": cid,
            "page": meta["page"],
            "clause": meta["clause"],
            "text": doc,
            "score": round(1.0 - dist, 4),
        })
    return out


def bm25_search(query: str, k: int = 5) -> list[dict]:
    """BM25 점수가 높은 청크 k개. 점수가 0인 청크는 제외한다."""
    index, ids, meta = get_bm25()
    scores = index.get_scores(content_tokens(query))
    order = sorted(range(len(ids)), key=lambda i: -scores[i])
    out = []
    for i in order:
        if len(out) >= k or scores[i] <= 0:
            break
        cid = ids[i]
        out.append({"chunk_id": cid, "page": meta[cid]["page"], "clause": meta[cid]["clause"],
                    "text": meta[cid]["text"], "score": round(float(scores[i]), 4)})
    return out


def rrf_fuse(rankings: list[list[str]], k: int = RRF_K) -> list[tuple[str, float]]:
    """여러 순위 목록(chunk_id 순서)을 RRF로 합친다. 반환: [(chunk_id, 점수)] 점수 높은 순."""
    score: dict[str, float] = {}
    for ranking in rankings:
        for rank, cid in enumerate(ranking, 1):
            score[cid] = score.get(cid, 0.0) + 1.0 / (k + rank)
    return sorted(score.items(), key=lambda x: -x[1])


def hybrid_pool(query: str, n: int = CANDIDATES) -> list[dict]:
    """벡터 Top-20과 BM25 Top-20을 RRF(k=60)로 합친 상위 n개. score = RRF 점수."""
    vec = vector_search(query, CANDIDATES)
    bm = bm25_search(query, CANDIDATES)
    meta = {r["chunk_id"]: r for r in vec + bm}
    fused = rrf_fuse([[r["chunk_id"] for r in vec], [r["chunk_id"] for r in bm]])
    out = []
    for cid, s in fused[:n]:
        r = meta[cid]
        out.append({"chunk_id": cid, "page": r["page"], "clause": r["clause"],
                    "text": r["text"], "score": round(s, 6)})
    return out


def hybrid_search(query: str, k: int = 5) -> list[dict]:
    """벡터 Top-20과 BM25 Top-20을 RRF(k=60)로 합친 상위 k개."""
    return hybrid_pool(query, k)


def retrieve(query: str, k: int = 5) -> list[dict]:
    """hybrid 후보 Top-20을 리랭커로 다시 채점해 상위 k개를 고른다. score = 리랭커 점수."""
    pool = hybrid_pool(query, CANDIDATES)
    scores = get_reranker().predict([(query, r["text"]) for r in pool], batch_size=len(pool), show_progress_bar=False)
    ranked = sorted(zip(pool, scores), key=lambda x: -float(x[1]))
    out = []
    for r, s in ranked[:k]:
        out.append({"chunk_id": r["chunk_id"], "page": r["page"], "clause": r["clause"],
                    "text": r["text"], "score": round(float(s), 4)})
    return out


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    q = sys.argv[1] if len(sys.argv) > 1 else "크라운치료란 무엇인가요?"
    for name, fn in [("vector", vector_search), ("hybrid", hybrid_search), ("retrieve", retrieve)]:
        print(name, [(r["chunk_id"], r["score"]) for r in fn(q, 3)])
