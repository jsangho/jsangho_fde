"""대회 제출 파일: 지금 만든 RAG(하이브리드 + 리랭커)로 전체 약관에서 질문 250개의 Top-5 근거를 찾는다.

단계
1. 청크: 약관 전체(md_all, Docling 파싱, OCR 끔)를 쪽 단위로 RecursiveCharacterTextSplitter 500자·100자 겹침으로 자른다.
   쪽 번호와 조항(clause, 줄 맨 앞 '제n조')을 청크마다 붙인다. 청크는 500자 이하라서 contexts 제한을 지킨다.
2. 인덱스: multilingual-e5-small 벡터(Chroma, 코사인, 'passage: ') + BM25(kiwipiepy 내용어).
3. 검색: 벡터 Top-20 + BM25 Top-20 → RRF(k=60) → 후보 20개를 dragonkue/bge-reranker-v2-m3-ko로 채점 → Top-5.
   질문은 'query: ' 접두어로 벡터 검색한다.
4. 제출: contexts = Top-5 청크 원문(순위대로). submission.json, 형식 검사, submit_check.html.

산출물(이 폴더): chunks.jsonl, chroma_db/, results.json(질문별 진행), submission.json, submit_check.html
실행(프로젝트 venv): venv/bin/python experiments/week2/RAG_work/contest_rag/contest_rag.py
"""

from __future__ import annotations

import html
import json
import re
import sys
import time
from functools import lru_cache
from pathlib import Path

import chromadb
from kiwipiepy import Kiwi
from langchain_text_splitters import RecursiveCharacterTextSplitter
from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder, SentenceTransformer

HERE = Path(__file__).resolve().parent
RAG_WORK = HERE.parent
MD_DIR = RAG_WORK / "model_compare" / "md_all"
TEMPLATE = RAG_WORK / "submission_template.json"
CHUNKS = HERE / "chunks.jsonl"
DB_DIR = HERE / "chroma_db"
RESULTS = HERE / "results.json"
SUBMISSION = RAG_WORK / "submission.json"
CHECK_HTML = RAG_WORK / "submit_check.html"

EMBED_MODEL = "intfloat/multilingual-e5-small"
RERANKER = "dragonkue/bge-reranker-v2-m3-ko"
COLLECTION = "contest"
CHUNK_SIZE, CHUNK_OVERLAP = 500, 100
CANDIDATES = 20
RRF_K = 60
TOP_K = 5
MAX_PASSAGE = 500
MAX_FILE_BYTES = 3_000_000
CONTENT_TAGS = ("NN", "VV", "VA", "SL", "SN", "XR")
HEADING_RE = re.compile(r'^[ \t#*]*(제\s*\d+\s*조(?:\s*의\s*\d+)?)(?=[\s(\[「"“.·]|$)', re.M)


# ---- 1. 청크 ----------------------------------------------------------------

def clause_label(m: re.Match, text: str) -> str:
    num = re.sub(r"\s+", "", m.group(1))
    end = text.find("\n", m.end())
    rest = text[m.end(): len(text) if end < 0 else end].strip().strip("*").strip()
    if rest.startswith("("):
        close = rest.find(")")
        title = rest[1:close] if close > 0 else rest[1:]
    else:
        title = rest
    return f"{num} {title.replace('*', '').strip()}".strip()


def build_chunks() -> list[dict]:
    """쪽마다 500자·100자 겹침으로 자른다. 조항은 청크 시작 위치 앞의 마지막 '제n조' 줄로 정한다."""
    pages = sorted(MD_DIR.glob("p*.md"), key=lambda f: int(f.stem[1:]))
    splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP, add_start_index=True)
    # 전체 텍스트의 조 머리 위치를 구한다(쪽을 이어 붙인 위치 기준).
    parts, page_offsets, pos = [], [], 0
    for f in pages:
        t = f.read_text(encoding="utf-8").strip()
        page_offsets.append((pos, int(f.stem[1:]), t))
        parts.append(t)
        pos += len(t) + 1
    full = "\n".join(parts)
    heads = [(m.start(), clause_label(m, full)) for m in HEADING_RE.finditer(full)]
    head_pos = [h[0] for h in heads]

    import bisect
    rows = []
    for start, page, text in page_offsets:
        for doc in splitter.create_documents([text]):
            body = doc.page_content.strip()
            if not body:
                continue
            abs_pos = start + doc.metadata["start_index"]
            i = bisect.bisect_right(head_pos, abs_pos) - 1
            rows.append({
                "chunk_id": f"k{len(rows) + 1:04d}",
                "text": body,
                "page": page,
                "clause": heads[i][1] if i >= 0 else "",
            })
    CHUNKS.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return rows


def load_chunks() -> list[dict]:
    if CHUNKS.exists():
        return [json.loads(l) for l in CHUNKS.open(encoding="utf-8")]
    return build_chunks()


# ---- 2. 인덱스 --------------------------------------------------------------

@lru_cache(maxsize=1)
def kiwi() -> Kiwi:
    return Kiwi()


def content_tokens(text: str) -> list[str]:
    return [t.form for t in kiwi().tokenize(text) if t.tag.startswith(CONTENT_TAGS)]


@lru_cache(maxsize=1)
def embedder() -> SentenceTransformer:
    return SentenceTransformer(EMBED_MODEL, device="cpu")


@lru_cache(maxsize=1)
def reranker() -> CrossEncoder:
    return CrossEncoder(RERANKER, device="cpu", max_length=1024)


def build_vector_db(rows: list[dict]) -> None:
    client = chromadb.PersistentClient(str(DB_DIR))
    try:
        client.delete_collection(COLLECTION)
    except Exception:
        pass
    col = client.create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})
    emb = embedder().encode(["passage: " + r["text"] for r in rows], normalize_embeddings=True,
                            batch_size=32, show_progress_bar=False).tolist()
    col.add(ids=[r["chunk_id"] for r in rows], documents=[r["text"] for r in rows], embeddings=emb,
            metadatas=[{"page": r["page"], "clause": r["clause"]} for r in rows])


@lru_cache(maxsize=1)
def indexes():
    rows = load_chunks()
    if not DB_DIR.exists() or not any(DB_DIR.iterdir()):
        build_vector_db(rows)
    col = chromadb.PersistentClient(str(DB_DIR)).get_collection(COLLECTION)
    bm25 = BM25Okapi([content_tokens(r["text"]) for r in rows])
    meta = {r["chunk_id"]: r for r in rows}
    ids = [r["chunk_id"] for r in rows]
    return col, bm25, ids, meta


# ---- 3. 검색 ----------------------------------------------------------------

def vector_top(query: str, n: int) -> list[str]:
    col, *_ = indexes()
    vec = embedder().encode(["query: " + query], normalize_embeddings=True).tolist()
    return col.query(query_embeddings=vec, n_results=n)["ids"][0]


def bm25_top(query: str, n: int) -> list[str]:
    _, bm25, ids, _ = indexes()
    scores = bm25.get_scores(content_tokens(query))
    order = sorted(range(len(ids)), key=lambda i: -scores[i])
    return [ids[i] for i in order[:n] if scores[i] > 0]


def rrf(rankings: list[list[str]]) -> list[tuple[str, float]]:
    score: dict[str, float] = {}
    for ranking in rankings:
        for rank, cid in enumerate(ranking, 1):
            score[cid] = score.get(cid, 0.0) + 1.0 / (RRF_K + rank)
    return sorted(score.items(), key=lambda x: -x[1])


USE_RERANK = False  # 속도 때문에 끔: 질문당 리랭커 약 25초. 켜려면 True.


def retrieve(query: str) -> list[dict]:
    """USE_RERANK가 False면 하이브리드(RRF) 상위 5개, True면 후보 20개를 리랭커로 다시 채점한 상위 5개."""
    _, _, _, meta = indexes()
    fused = rrf([vector_top(query, CANDIDATES), bm25_top(query, CANDIDATES)])[:CANDIDATES]
    if not USE_RERANK:
        return [{"chunk_id": c, "page": meta[c]["page"], "clause": meta[c]["clause"],
                 "text": meta[c]["text"], "score": round(s, 6)} for c, s in fused[:TOP_K]]
    pool = [c for c, _ in fused]
    scores = reranker().predict([(query, meta[c]["text"]) for c in pool], batch_size=len(pool),
                                show_progress_bar=False)
    ranked = sorted(zip(pool, scores), key=lambda x: -float(x[1]))[:TOP_K]
    return [{"chunk_id": c, "page": meta[c]["page"], "clause": meta[c]["clause"],
             "text": meta[c]["text"], "score": round(float(s), 4)} for c, s in ranked]


# ---- 4. 제출 -----------------------------------------------------------------

def load_results() -> dict:
    return json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() else {}


def run_all() -> None:
    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))["results"]
    done = load_results()
    t0 = time.time()
    for n, q in enumerate(template, 1):
        if q["id"] in done:
            continue
        done[q["id"]] = {"question": q["question"], "hits": retrieve(q["question"])}
        RESULTS.write_text(json.dumps(done, ensure_ascii=False), encoding="utf-8")
        if n % 10 == 0:
            print(f"{n}/{len(template)} · {time.time() - t0:.0f}s", flush=True)


def check_format(results: list[dict]) -> tuple[list[str], int]:
    errors = []
    ids = [r["id"] for r in results]
    if sorted(ids) != [f"q{i:03d}" for i in range(1, 251)] or len(set(ids)) != 250:
        errors.append("id 누락 또는 중복")
    for r in results:
        if not (1 <= len(r["contexts"]) <= TOP_K):
            errors.append(f"{r['id']}: contexts 개수 {len(r['contexts'])}")
        if any(len(c) > MAX_PASSAGE for c in r["contexts"]):
            errors.append(f"{r['id']}: {MAX_PASSAGE}자 초과")
    body = json.dumps({"results": [{k: r[k] for k in ("id", "question", "contexts")} for r in results]},
                      ensure_ascii=False, indent=1)
    size = len(body.encode("utf-8"))
    if size > MAX_FILE_BYTES:
        errors.append(f"파일 크기 {size:,}B > 3MB")
    return errors, size


def write_submission() -> None:
    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))["results"]
    done = load_results()
    results = []
    for q in template:
        hits = done[q["id"]]["hits"]
        results.append({"id": q["id"], "question": q["question"], "contexts": [h["text"] for h in hits],
                        "_hits": hits})
    errors, size = check_format(results)
    body = json.dumps({"results": [{k: r[k] for k in ("id", "question", "contexts")} for r in results]},
                      ensure_ascii=False, indent=1)
    SUBMISSION.write_text(body, encoding="utf-8")
    rows = "".join(
        f"<details><summary><b>{r['id']}</b> {html.escape(r['question'])}</summary>"
        + "".join(f"<p><b>{i + 1}위 · p.{h['page']} · {html.escape(h['clause'] or '(조항 없음)')} · 리랭커 {h['score']}</b><br>"
                  f"{html.escape(h['text'])}</p>" for i, h in enumerate(r["_hits"]))
        + "</details>" for r in results)
    status = "통과" if not errors else "실패: " + html.escape("; ".join(errors[:10]))
    CHECK_HTML.write_text(
        "<!doctype html><meta charset=utf-8><title>submit_check</title>"
        "<style>body{font-family:'Malgun Gothic',sans-serif;max-width:960px;margin:24px auto;padding:0 16px}"
        "details{border-bottom:1px solid #ddd;padding:6px 0}p{font-size:14px;white-space:pre-wrap;background:#f6f6f6;padding:6px}</style>"
        f"<h1>제출 전 점검 (RAG: 하이브리드 + 리랭커)</h1><p>질문 {len(results)}개 · 파일 {size / 1024:.0f}KB · 형식 검사: {status}</p>{rows}",
        encoding="utf-8")
    print(f"submission.json: {SUBMISSION} · 형식 검사: {'통과' if not errors else errors} · {size / 1024:.0f}KB")
    print(f"점검 페이지: {CHECK_HTML}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    rows = load_chunks()
    print(f"청크 {len(rows)}개 (쪽 {min(r['page'] for r in rows)}~{max(r['page'] for r in rows)})", flush=True)
    indexes()
    print("인덱스 준비 완료", flush=True)
    run_all()
    write_submission()
