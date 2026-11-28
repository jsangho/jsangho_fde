"""4단계: 검색 함수 vector_search(query, k), bm25_search(query, k), hybrid_search(query, k).

- vector_search: 질문 앞에 'query: '를 붙여 multilingual-e5-small로 임베딩한다(정규화).
  Chroma 컬렉션 policy에서 코사인 거리로 가까운 k개를 찾는다.
  score = 1 - 거리 = 코사인 유사도 (높을수록 가깝다).
- bm25_search: chunks.jsonl로 BM25Okapi 인덱스를 만든다. 토큰은 kiwipiepy 형태소 분석으로
  내용어(명사, 동사·형용사 어간, 어근, 외국어, 숫자)만 남긴다. score = BM25 점수.
  점수가 0인 청크는 제외한다.
- hybrid_search: BM25 Top-20과 Vector Top-20을 RRF(k=60)로 합친다.
  RRF 점수 = sum(1 / (60 + 순위)), 순위는 1부터. score = RRF 점수.
  rerank=True면 그 후보 20개를 cross-encoder(mmarco-mMiniLMv2)로 다시 채점한다.
- retrieve: hybrid_search(rerank=True)의 최종 검색. score = 리랭커 점수.

반환(모두 공통): [{chunk_id, page, clause, text, score}, ...]  (score 내림차순)
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

import chromadb
from chromadb.config import Settings
from kiwipiepy import Kiwi
from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder, SentenceTransformer

HERE = Path(__file__).resolve().parent
# 기본: 36~45쪽 베이스라인 인덱스. RAG_DIR 환경변수가 있으면 그 폴더의 chroma_db와 chunks.jsonl을 쓴다
# (평가용 다른 범위 인덱스를 같은 코드로 검색하기 위함).
_RAG_DIR = os.environ.get("RAG_DIR")
if _RAG_DIR:
    DB_DIR = Path(_RAG_DIR) / "chroma_db"
    CHUNKS = Path(_RAG_DIR) / "chunks.jsonl"
else:
    DB_DIR = HERE / "chroma_db"
    CHUNKS = HERE.parent / "chunking" / "chunks.jsonl"
COLLECTION = "policy"
MODEL_NAME = "intfloat/multilingual-e5-small"
RERANKER_NAME = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"

CANDIDATES = 20   # 하이브리드에서 각 방식이 내는 후보 수
RRF_K = 60        # RRF 상수
# 내용어 품사: 일반명사, 고유명사, 수사, 외국어, 숫자, 동사, 형용사, 어근
CONTENT_TAGS = ("NNG", "NNP", "NR", "SL", "SN", "VV", "VA", "XR")


@lru_cache(maxsize=1)
def _model() -> SentenceTransformer:
    return SentenceTransformer(MODEL_NAME, device="cpu")


@lru_cache(maxsize=1)
def _collection():
    client = chromadb.PersistentClient(path=str(DB_DIR), settings=Settings(anonymized_telemetry=False))
    return client.get_collection(COLLECTION)


def vector_search(query: str, k: int = 5) -> list[dict]:
    if not query.strip():
        return []
    k = max(1, min(int(k), 67))
    emb = _model().encode("query: " + query.strip(), normalize_embeddings=True).tolist()
    res = _collection().query(
        query_embeddings=[emb],
        n_results=k,
        include=["documents", "metadatas", "distances"],
    )
    out = []
    for cid, doc, meta, dist in zip(
        res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]
    ):
        out.append({
            "chunk_id": cid,
            "page": int(meta["page"]),
            "clause": meta.get("clause", ""),
            "text": doc,
            "score": round(1.0 - float(dist), 4),
        })
    return out


@lru_cache(maxsize=1)
def _reranker() -> CrossEncoder:
    return CrossEncoder(RERANKER_NAME, device="cpu")


@lru_cache(maxsize=1)
def _kiwi() -> Kiwi:
    return Kiwi()


def _tokenize(text: str) -> list[str]:
    """내용어 형태소만 남긴다. 조사·어미·기호·의존명사는 뺀다."""
    return [
        t.form.lower()
        for t in _kiwi().tokenize(text)
        if t.tag.startswith(CONTENT_TAGS)
    ]


@lru_cache(maxsize=1)
def _chunk_rows() -> list[dict]:
    with CHUNKS.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


@lru_cache(maxsize=1)
def _bm25():
    return BM25Okapi([_tokenize(r["text"]) for r in _chunk_rows()])


def bm25_search(query: str, k: int = 5) -> list[dict]:
    if not query.strip():
        return []
    k = max(1, min(int(k), 67))
    tokens = _tokenize(query)
    if not tokens:
        return []
    scores = _bm25().get_scores(tokens)
    rows = _chunk_rows()
    order = sorted(range(len(rows)), key=lambda i: scores[i], reverse=True)
    out = []
    for i in order[:k]:
        if scores[i] <= 0:
            break
        r = rows[i]
        out.append({
            "chunk_id": r["chunk_id"],
            "page": int(r["page"]),
            "clause": r.get("clause", ""),
            "text": r["text"],
            "score": round(float(scores[i]), 4),
        })
    return out


def hybrid_search(query: str, k: int = 5, rerank: bool = False) -> list[dict]:
    """rerank=False: RRF 점수 순 Top-k (score = RRF 점수).
    rerank=True: 같은 RRF 후보 20개를 리랭커로 다시 채점해 Top-k (score = 리랭커 점수)."""
    if not query.strip():
        return []
    k = max(1, min(int(k), 67))
    vec = vector_search(query, CANDIDATES)
    bm = bm25_search(query, CANDIDATES)
    fused: dict[str, float] = {}
    info: dict[str, dict] = {}
    for ranked in (vec, bm):
        for rank, r in enumerate(ranked, start=1):
            fused[r["chunk_id"]] = fused.get(r["chunk_id"], 0.0) + 1.0 / (RRF_K + rank)
            info.setdefault(r["chunk_id"], r)
    cand = sorted(fused, key=lambda cid: fused[cid], reverse=True)[:CANDIDATES]
    if rerank:
        scores = _reranker().predict([(query.strip(), info[cid]["text"]) for cid in cand])
        order = sorted(range(len(cand)), key=lambda i: float(scores[i]), reverse=True)[:k]
        return [
            {
                "chunk_id": cand[i],
                "page": info[cand[i]]["page"],
                "clause": info[cand[i]]["clause"],
                "text": info[cand[i]]["text"],
                "score": round(float(scores[i]), 4),
            }
            for i in order
        ]
    return [
        {
            "chunk_id": cid,
            "page": info[cid]["page"],
            "clause": info[cid]["clause"],
            "text": info[cid]["text"],
            "score": round(fused[cid], 6),
        }
        for cid in cand[:k]
    ]


def retrieve(query: str, k: int = 5) -> list[dict]:
    """최종 검색: 하이브리드 후보 20개를 리랭커로 다시 채점한 Top-k.
    반환: [{chunk_id, page, clause, text, score(리랭커 점수)}, ...] (score 내림차순)"""
    return hybrid_search(query, k, rerank=True)


def all_chunks() -> list[dict]:
    """DB의 청크 전체를 chunk_id 순서로 돌려준다(화면 오른쪽 탭용)."""
    got = _collection().get(include=["documents", "metadatas"])
    rows = [
        {
            "chunk_id": cid,
            "page": int(meta["page"]),
            "section": meta.get("section", ""),
            "clause": meta.get("clause", ""),
            "text": doc,
        }
        for cid, doc, meta in zip(got["ids"], got["documents"], got["metadatas"])
    ]
    return sorted(rows, key=lambda r: r["chunk_id"])


if __name__ == "__main__":
    import sys

    q = " ".join(sys.argv[1:]) or "크라운치료란 무엇인가요?"
    for i, r in enumerate(vector_search(q, 3), start=1):
        print(f"{i}. {r['score']:.4f} p{r['page']} {r['clause']} | {r['chunk_id']}")
        print("   " + r["text"][:80].replace("\n", " "))
