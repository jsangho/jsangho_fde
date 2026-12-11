"""v3 + 리랭커 교체: cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 (CPU, 입력 512)

v3: 겹치는 청크(500자, 250자 간격) + 리랭커(후보 10, 입력 384).

청크 만들기: v2 청크 중 같은 조항·특약이 이어지는 것을 이어 붙인 뒤 500자 창을 250자씩 밀어 자른다.
v2 인덱스(chroma_db_v2)는 건드리지 않고 이 폴더의 chroma_db_v3에 새로 만든다.
결과: submission_v3_mmarco.json (이 폴더)
실행: venv/bin/python experiments/week2/RAG_work/contest_rag_v2/rerank/v3/run_v3_rerank_fast.py
"""
import json
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
V2 = HERE.parent.parent
sys.path.insert(0, str(V2))
sys.stdout.reconfigure(encoding="utf-8")

import contest_rag_v2 as V
from sentence_transformers import CrossEncoder

WIN, STRIDE = 500, 250


def build_v3(src: Path, dst: Path) -> list[dict]:
    rows = [json.loads(l) for l in src.open(encoding="utf-8")]
    groups, cur, key = [], [], None
    for r in rows:
        k = (r.get("clause", ""), r.get("special", ""))
        if cur and k != key:
            groups.append(cur)
            cur = []
        cur.append(r)
        key = k
    if cur:
        groups.append(cur)
    out = []
    for g in groups:
        text = "\n".join(r["text"] for r in g)
        starts = list(range(0, max(1, len(text) - WIN + STRIDE), STRIDE))
        for s in starts:
            body = text[s:s + WIN].strip()
            if len(body) < 30:
                continue
            out.append({"chunk_id": f"w{len(out) + 1:04d}", "text": body, "page": g[0]["page"],
                        "section": g[0].get("section", ""), "clause": g[0].get("clause", ""),
                        "special": g[0].get("special", "")})
    dst.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out), encoding="utf-8")
    return out


CHUNKS_V3 = HERE / "chunks_v3.jsonl"
V.CHUNKS = CHUNKS_V3
V.DB_DIR = HERE / "chroma_db_v3"
V.RERANKER = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
V.USE_RERANK = True
V.CANDIDATES = 10
V.RESULTS = HERE / "results_v3_mmarco.json"
V.SUBMISSION = HERE / "submission_v3_mmarco.json"
V.CHECK_HTML = HERE / "submit_check_v3_mmarco.html"


@lru_cache(maxsize=1)
def fast_reranker() -> CrossEncoder:
    return CrossEncoder(V.RERANKER, device="cpu", max_length=512)


V.reranker = fast_reranker

import re
import unicodedata


def norm(text: str) -> str:
    """채점 기준과 같은 방식: NFKC, 공백·문장부호 제거, 소문자."""
    t = unicodedata.normalize("NFKC", text).lower()
    return re.sub(r"[\s\W_]+", "", t)


def bigrams(text: str) -> list[str]:
    t = norm(text)
    return [t[i:i + 2] for i in range(len(t) - 1)]


def redundant(a: str, picked: list[str]) -> bool:
    """글자 2-gram의 80% 이상이 이미 고른 passage에 있으면 중복으로 본다(겹치는 창은 50% 정도라 남긴다)."""
    ba = bigrams(a)
    if not ba:
        return True
    for p in picked:
        bp = set(bigrams(p))
        if sum(1 for g in ba if g in bp) / len(ba) >= 0.8:
            return True
    return False


SPECIAL_CORE = {}  # 특약명(괄호 앞 부분, 정규화) -> 특약명 원문


def special_core(name: str) -> str:
    return norm(name.split("(")[0])


def matched_specials(query: str) -> set[str]:
    q = norm(query)
    return {core for core in SPECIAL_CORE if core and core in q}


def retrieve_v3(query: str) -> list[dict]:
    _, _, _, meta = V.indexes()
    fused = V.rrf([V.vector_top(query, V.CANDIDATES), V.bm25_top(query, V.CANDIDATES)])[:V.CANDIDATES]
    pool = [c for c, _ in fused]
    scores = V.reranker().predict([(query, V.header(meta[c]) + "\n" + meta[c]["text"]) for c in pool],
                                  batch_size=len(pool), show_progress_bar=False)
    ranked = sorted(zip(pool, scores), key=lambda x: -float(x[1]))
    # 질문이 특약을 가리키면 그 특약의 청크를 앞으로 보낸다(순서 안에서는 리랭커 점수 순서 유지).
    hits = matched_specials(query)
    if hits:
        ranked = sorted(ranked, key=lambda x: 0 if special_core(meta[x[0]]["special"]) in hits and meta[x[0]]["special"] else 1)
    picked: list[dict] = []
    for cid, s in ranked:
        t = meta[cid]["text"]
        if redundant(t, [p["text"] for p in picked]):
            continue
        picked.append({"chunk_id": cid, "page": meta[cid]["page"], "clause": meta[cid]["clause"],
                       "special": meta[cid]["special"], "text": t, "score": round(float(s), 4)})
        if len(picked) == V.TOP_K:
            break
    return picked


V.retrieve = retrieve_v3

if __name__ == "__main__":
    src = V2 / "chunks_v2.jsonl"
    rows = build_v3(src, CHUNKS_V3)
    for r in rows:
        if r.get("special"):
            SPECIAL_CORE[special_core(r["special"])] = r["special"]
    print(f"v3 청크 {len(rows)}개 (v2 577개, 250자 간격)", flush=True)
    V.indexes()
    print("인덱스 준비 완료", flush=True)
    V.run_all()
    V.write_submission(rows)
    print("완료", flush=True)
