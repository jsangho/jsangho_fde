"""대회 제출 파일 v2: 규칙 정리 후 다시 만든 RAG (하이브리드 검색, 리랭커 선택).

v2에서 고친 것 (v1 대비)
- 파싱 정리: 표지·고객 안내·목차·간지·빈 쪽 제거, 마크다운 기호와 '<!-- image -->' 제거, 표는 행 단위 텍스트로 풀기.
- 청킹: 조(제n조) 단위로 자르고 500자 이하로 나눈다. 겹침 없이 줄 단위로 채운다(중복 방지).
  150자 미만 조각은 뒤 조각과 합친다(500자 이하일 때).
- 메타데이터: page, section(관), clause(조항), special(특약명, 목차 기준).
- 검색: 벡터(e5-small, 'passage:'에 특약·조항 머리말 포함) + BM25(조항 번호·특약명 포함) → RRF(k=60) → 상위 5개.
  상위 5개끼리 내용이 겹치면 뒤 것을 건너뛴다.
- 리랭커: USE_RERANK로 켠다(기본 끔). 켜면 후보 CANDIDATES개를 dragonkue/bge-reranker-v2-m3-ko로 다시 채점.

산출물(이 폴더): chunks_v2.jsonl, chroma_db_v2/, results_v2.json, stats_v2.json
제출 파일은 RAG_work/submission.json, RAG_work/submit_check.html에 덮어쓴다(v1 사본은 contest_rag/ 에 있다).
실행(프로젝트 venv): venv/bin/python experiments/week2/RAG_work/contest_rag_v2/contest_rag_v2.py
"""

from __future__ import annotations

import bisect
import html
import json
import re
import sys
import time
from functools import lru_cache
from pathlib import Path

import chromadb
import pymupdf
from kiwipiepy import Kiwi
from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder, SentenceTransformer

HERE = Path(__file__).resolve().parent
RAG_WORK = HERE.parent
PDF = RAG_WORK / "policy.pdf"
MD_DIR = RAG_WORK / "model_compare" / "md_all"
TEMPLATE = RAG_WORK / "submission_template.json"
CHUNKS = HERE / "chunks_v2.jsonl"
DB_DIR = HERE / "chroma_db_v2"
RESULTS = HERE / "results_v2.json"
STATS = HERE / "stats_v2.json"
SUBMISSION = RAG_WORK / "submission.json"
CHECK_HTML = RAG_WORK / "submit_check.html"

DROP_PAGES = {1, 2, 6, 7, 8, 9, 10, 11}  # 표지, 고객 안내(빈 쪽 포함), 목차 3쪽, 가이드북 간지
MAX_LEN = 500
MIN_LEN = 150
EMBED_MODEL = "intfloat/multilingual-e5-small"
RERANKER = "dragonkue/bge-reranker-v2-m3-ko"
CANDIDATES = 20
RRF_K = 60
TOP_K = 5
MAX_FILE_BYTES = 3_000_000
CONTENT_TAGS = ("NN", "VV", "VA", "SL", "SN", "XR")
USE_RERANK = False  # 켜면 리랭커가 후보를 다시 채점한다(질문당 시간이 크게 늘어남)

ARTICLE_RE = re.compile(r'^\s*제\s*\d+\s*조(?:\s*의\s*\d+)?(?=[\s(\[「"“.·]|$)')
SECTION_RE = re.compile(r"^제\s*\d+\s*관")


# ---- 1. 정리 ----------------------------------------------------------------

def clean_lines(md: str) -> list[str]:
    out = []
    for raw in md.replace("<!-- image -->", "").splitlines():
        line = html.unescape(raw).strip()
        if not line or re.fullmatch(r"[\|\-\s:]+", line):  # 표 구분선, 빈 줄
            continue
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            cells = [c for c in cells if c and not re.fullmatch(r"-+", c)]
            line = " | ".join(cells)
        line = re.sub(r"^#+\s*", "", line)
        line = re.sub(r"^[-*]\s+", "", line)
        line = re.sub(r"\s{2,}", " ", line).strip()
        if line:
            out.append(line)
    return out


def page_lines() -> list[tuple[str, int]]:
    rows = []
    for f in sorted(MD_DIR.glob("p*.md"), key=lambda f: int(f.stem[1:])):
        page = int(f.stem[1:])
        if page in DROP_PAGES:
            continue
        for line in clean_lines(f.read_text(encoding="utf-8")):
            rows.append((line, page))
    return rows


# ---- 2. 목차 기준 관·특약 -----------------------------------------------------

def toc_index() -> list[tuple[int, str, str]]:
    """(쪽, 관, 특약명) 목록. 목차 2단계 항목 중 '제n관'과 '특약'을 구분한다."""
    doc = pymupdf.open(PDF)
    toc = doc.get_toc()
    doc.close()
    entries = [(pg, title.strip()) for lvl, title, pg in toc if lvl == 2]
    return entries


def section_and_special(page: int, entries: list[tuple[int, str]]) -> tuple[str, str]:
    section, special = "", ""
    last = None
    for pg, title in entries:
        if pg <= page:
            last = title
            if SECTION_RE.match(title):
                section = title
    if last and "특약" in last:
        special = last
    return section, special


# ---- 3. 청킹 ----------------------------------------------------------------

def split_long(line: str) -> list[str]:
    """한 줄이 500자를 넘으면 문장 경계에서, 그래도 길면 글자 단위로 나눈다."""
    if len(line) <= MAX_LEN:
        return [line]
    sents = re.split(r"(?<=[.다요])\s+", line)
    pieces, cur = [], ""
    for s in sents:
        while len(s) > MAX_LEN:
            if cur:
                pieces.append(cur)
                cur = ""
            pieces.append(s[:MAX_LEN])
            s = s[MAX_LEN:]
        if len(cur) + len(s) + 1 <= MAX_LEN:
            cur = (cur + " " + s).strip()
        else:
            pieces.append(cur)
            cur = s
    if cur:
        pieces.append(cur)
    return pieces


def build_chunks() -> list[dict]:
    rows = page_lines()
    entries = toc_index()
    # 조 단위 묶음: (조항, [(줄, 쪽)])
    units: list[tuple[str, list[tuple[str, int]]]] = []
    clause = ""
    for line, page in rows:
        if ARTICLE_RE.match(line):
            clause = line[:200]
            units.append((clause, []))
        elif not units:
            units.append(("", []))
        units[-1][1].append((line, page))

    chunks: list[dict] = []
    for clause, lines in units:
        cur, cur_page = "", None
        for line, page in lines:
            for piece in split_long(line):
                add = piece if not cur else cur + "\n" + piece
                if len(add) <= MAX_LEN:
                    cur = add
                    cur_page = cur_page or page
                else:
                    chunks.append({"text": cur, "page": cur_page, "clause": clause})
                    cur, cur_page = piece, page
        if cur:
            chunks.append({"text": cur, "page": cur_page, "clause": clause})

    # 150자 미만 조각은 뒤 조각과 합친다(500자 이하일 때만). 합치면 앞 조각의 조항을 쓴다.
    merged: list[dict] = []
    for c in chunks:
        if merged and len(merged[-1]["text"]) < MIN_LEN and len(merged[-1]["text"]) + 1 + len(c["text"]) <= MAX_LEN:
            merged[-1]["text"] += "\n" + c["text"]
        else:
            merged.append(dict(c))
    if len(merged) >= 2 and len(merged[-1]["text"]) < MIN_LEN and len(merged[-2]["text"]) + 1 + len(merged[-1]["text"]) <= MAX_LEN:
        merged[-2]["text"] += "\n" + merged[-1]["text"]
        merged.pop()

    out = []
    for i, c in enumerate(merged, 1):
        section, special = section_and_special(c["page"], entries)
        out.append({"chunk_id": f"v{i:04d}", "text": c["text"], "page": c["page"],
                    "section": section, "clause": c["clause"], "special": special})
    CHUNKS.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out), encoding="utf-8")
    return out


def load_chunks() -> list[dict]:
    if CHUNKS.exists():
        return [json.loads(l) for l in CHUNKS.open(encoding="utf-8")]
    return build_chunks()


# ---- 4. 인덱스 --------------------------------------------------------------

@lru_cache(maxsize=1)
def kiwi() -> Kiwi:
    return Kiwi()


def content_tokens(text: str) -> list[str]:
    return [t.form for t in kiwi().tokenize(text) if t.tag.startswith(CONTENT_TAGS)]


def header(c: dict) -> str:
    return " ".join(x for x in [c["special"], c["clause"]] if x)


@lru_cache(maxsize=1)
def embedder() -> SentenceTransformer:
    return SentenceTransformer(EMBED_MODEL, device="cpu")


@lru_cache(maxsize=1)
def reranker() -> CrossEncoder:
    return CrossEncoder(RERANKER, device="cpu", max_length=1024)


@lru_cache(maxsize=1)
def indexes():
    rows = load_chunks()
    client = chromadb.PersistentClient(str(DB_DIR))
    try:
        col = client.get_collection("contest_v2")
        if col.count() != len(rows):
            raise ValueError
    except Exception:
        try:
            client.delete_collection("contest_v2")
        except Exception:
            pass
        col = client.create_collection("contest_v2", metadata={"hnsw:space": "cosine"})
        emb = embedder().encode(["passage: " + header(r) + "\n" + r["text"] for r in rows],
                                normalize_embeddings=True, batch_size=32, show_progress_bar=False).tolist()
        col.add(ids=[r["chunk_id"] for r in rows], documents=[r["text"] for r in rows], embeddings=emb,
                metadatas=[{"page": r["page"]} for r in rows])
    bm25 = BM25Okapi([content_tokens(header(r) + " " + r["text"]) for r in rows])
    ids = [r["chunk_id"] for r in rows]
    meta = {r["chunk_id"]: r for r in rows}
    return col, bm25, ids, meta


# ---- 5. 검색 ----------------------------------------------------------------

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


def overlaps(a: str, b: str) -> bool:
    """두 passage가 같은 내용을 담는지: 한쪽이 다른 쪽을 포함하거나, 60자 이상 같은 구간이 있다."""
    if a in b or b in a:
        return True
    step = 60
    return any(a[i:i + step] in b for i in range(0, max(1, len(a) - step), 20))


def retrieve(query: str) -> list[dict]:
    _, _, _, meta = indexes()
    fused = rrf([vector_top(query, CANDIDATES), bm25_top(query, CANDIDATES)])[:CANDIDATES]
    if USE_RERANK:
        pool = [c for c, _ in fused]
        scores = reranker().predict([(query, header(meta[c]) + "\n" + meta[c]["text"]) for c in pool],
                                    batch_size=len(pool), show_progress_bar=False)
        ranked = sorted(zip(pool, scores), key=lambda x: -float(x[1]))
    else:
        ranked = fused
    picked: list[dict] = []
    for cid, s in ranked:
        t = meta[cid]["text"]
        if any(overlaps(t, p["text"]) for p in picked):
            continue
        picked.append({"chunk_id": cid, "page": meta[cid]["page"], "clause": meta[cid]["clause"],
                       "special": meta[cid]["special"], "text": t,
                       "score": round(float(s), 4)})
        if len(picked) == TOP_K:
            break
    return picked


# ---- 6. 실행과 제출 -------------------------------------------------------------

def run_all() -> None:
    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))["results"]
    done = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() else {}
    t0 = time.time()
    for n, q in enumerate(template, 1):
        if q["id"] in done:
            continue
        done[q["id"]] = {"question": q["question"], "hits": retrieve(q["question"])}
        if n % 25 == 0 or n == len(template):
            RESULTS.write_text(json.dumps(done, ensure_ascii=False), encoding="utf-8")
            print(f"{n}/{len(template)} · {time.time() - t0:.0f}s", flush=True)
    RESULTS.write_text(json.dumps(done, ensure_ascii=False), encoding="utf-8")


def stats(chunks: list[dict], results: list[dict]) -> dict:
    lens = [len(c["text"]) for c in chunks]
    ctx = [c for r in results for c in r["contexts"]]
    dup_q = 0
    for r in results:
        cs = r["contexts"]
        if any(overlaps(cs[i], cs[j]) for i in range(len(cs)) for j in range(i + 1, len(cs))):
            dup_q += 1
    return {
        "chunks": len(chunks),
        "chunk_under_150": sum(1 for x in lens if x < MIN_LEN),
        "chunk_over_500": sum(1 for x in lens if x > MAX_LEN),
        "chunk_toc_pages": sum(1 for c in chunks if c["page"] in DROP_PAGES),
        "chunks_with_special": sum(1 for c in chunks if c["special"]),
        "contexts": len(ctx),
        "context_under_150": sum(1 for x in ctx if len(x) < MIN_LEN),
        "context_over_500": sum(1 for x in ctx if len(x) > MAX_LEN),
        "context_markdown": sum(1 for x in ctx if re.search(r"^#|\|---|<!-- image -->", x, re.M)),
        "questions_with_overlap": dup_q,
        "rerank": USE_RERANK,
    }


def write_submission(chunks: list[dict]) -> None:
    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))["results"]
    done = json.loads(RESULTS.read_text(encoding="utf-8"))
    results = []
    for q in template:
        hits = done[q["id"]]["hits"]
        results.append({"id": q["id"], "question": q["question"],
                        "contexts": [h["text"] for h in hits], "_hits": hits})
    ids = [r["id"] for r in results]
    errors = []
    if sorted(ids) != [f"q{i:03d}" for i in range(1, 251)] or len(set(ids)) != 250:
        errors.append("id 누락 또는 중복")
    for r in results:
        if not (1 <= len(r["contexts"]) <= TOP_K):
            errors.append(f"{r['id']}: contexts 개수")
        if any(len(c) > MAX_LEN for c in r["contexts"]):
            errors.append(f"{r['id']}: 500자 초과")
    body = json.dumps({"results": [{k: r[k] for k in ("id", "question", "contexts")} for r in results]},
                      ensure_ascii=False, indent=1)
    size = len(body.encode("utf-8"))
    if size > MAX_FILE_BYTES:
        errors.append("파일 3MB 초과")
    SUBMISSION.write_text(body, encoding="utf-8")

    st = stats(chunks, results)
    st["format_errors"] = errors
    st["file_kb"] = round(size / 1024)
    STATS.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")

    rows = "".join(
        f"<details><summary><b>{r['id']}</b> {html.escape(r['question'])}</summary>"
        + "".join(f"<p><b>{i + 1}위 · p.{h['page']} · {html.escape(h['special'] or '-')} · "
                  f"{html.escape(h['clause'] or '(조항 없음)')}</b><br>{html.escape(h['text'])}</p>"
                  for i, h in enumerate(r["_hits"]))
        + "</details>" for r in results)
    status = "통과" if not errors else "실패: " + html.escape("; ".join(errors[:10]))
    CHECK_HTML.write_text(
        "<!doctype html><meta charset=utf-8><title>submit_check</title>"
        "<style>body{font-family:'Malgun Gothic',sans-serif;max-width:960px;margin:24px auto;padding:0 16px}"
        "details{border-bottom:1px solid #ddd;padding:6px 0}p{font-size:14px;white-space:pre-wrap;background:#f6f6f6;padding:6px}</style>"
        f"<h1>제출 전 점검 (v2)</h1><p>질문 {len(results)}개 · 파일 {size / 1024:.0f}KB · 형식 검사: {status}</p>{rows}",
        encoding="utf-8")
    print(json.dumps(st, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    chunks = load_chunks()
    print(f"청크 {len(chunks)}개", flush=True)
    indexes()
    print("인덱스 준비 완료", flush=True)
    run_all()
    write_submission(chunks)
