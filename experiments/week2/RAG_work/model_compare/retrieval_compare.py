"""검색 구성 비교 (약관 전체 조 단위 청크).

구성
- 벡터: dragonkue/BGE-m3-ko, nlpai-lab/KURE-v1 (CPU, 문서 접두어 없음)
- BM25: kiwipiepy 형태소(명사·동사·형용사·숫자·외국어)로 자른 토큰
- 하이브리드: 벡터 순위와 BM25 순위를 RRF(k=60)로 합침
- 리랭커: BAAI/bge-reranker-v2-m3 (CPU, 쌍당 최대 1024토큰), 1단계 상위 POOL개를 다시 정렬

조합: BM25 단독(참고) + 모델 2개 × {벡터, 하이브리드} × {리랭커 없음, 리랭커}
지표: Recall@5, Hit@1, MRR@5. 정답은 질문을 만든 조 단위 하나.

산출물: retrieval_results.json, retrieval_compare.html, cache/ (임베딩·리랭커 점수 캐시)

실행(프로젝트 venv):
    venv/bin/python experiments/week2/RAG_work/model_compare/retrieval_compare.py --pool 10
"""

from __future__ import annotations

import argparse
import html
import json
import math
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
UNITS = HERE / "units_all.jsonl"
EVAL = HERE / "eval_all.json"
CACHE = HERE / "cache"
OUT_JSON = HERE / "retrieval_results.json"
OUT_HTML = HERE / "retrieval_compare.html"

DENSE = [("bge-m3-ko", "dragonkue/BGE-m3-ko"), ("kure-v1", "nlpai-lab/KURE-v1")]
RERANKER = "BAAI/bge-reranker-v2-m3"
RRF_K = 60
TOPK = 5
KEEP_TAGS = ("NN", "VV", "VA", "SL", "SN", "XR")


# ---- 토큰화·BM25 ------------------------------------------------------------

_kiwi = None


def tokenize(text: str) -> list[str]:
    global _kiwi
    if _kiwi is None:
        from kiwipiepy import Kiwi
        _kiwi = Kiwi()
    return [t.form for t in _kiwi.tokenize(text) if t.tag.startswith(KEEP_TAGS)]


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(d) for d in docs]
        self.dl = np.array([len(d) for d in docs], dtype=float)
        self.avgdl = self.dl.mean()
        df = Counter()
        for c in self.tf:
            df.update(c.keys())
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, q: list[str]) -> np.ndarray:
        s = np.zeros(len(self.tf))
        norm = self.k1 * (1 - self.b + self.b * self.dl / self.avgdl)
        for t in set(q):
            if t not in self.idf:
                continue
            for i, c in enumerate(self.tf):
                f = c.get(t, 0)
                if f:
                    s[i] += self.idf[t] * f * (self.k1 + 1) / (f + norm[i])
        return s


# ---- 임베딩·리랭커 (캐시) ----------------------------------------------------

def dense_embeddings(key: str, name: str, docs: list[str], queries: list[str]):
    CACHE.mkdir(exist_ok=True)
    dpath, qpath = CACHE / f"{key}_docs.npy", CACHE / f"{key}_queries.npy"
    if dpath.exists() and qpath.exists():
        return np.load(dpath), np.load(qpath)
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(name, device="cpu")
    t0 = time.perf_counter()
    D = model.encode(docs, normalize_embeddings=True, batch_size=4, show_progress_bar=False)
    Q = model.encode(queries, normalize_embeddings=True, batch_size=16, show_progress_bar=False)
    print(f"  {key}: 임베딩 {time.perf_counter() - t0:.0f}s, max_seq_length={model.max_seq_length}", flush=True)
    np.save(dpath, D)
    np.save(qpath, Q)
    return D, Q


def save_pairs(pairs: dict[tuple[int, str], float], path: Path) -> None:
    CACHE.mkdir(exist_ok=True)
    path.write_text(json.dumps({f"{i}|{c}": s for (i, c), s in pairs.items()}), encoding="utf-8")


def rerank_scores(pairs: dict[tuple[int, str], float], need: list[tuple[int, str]], queries: list[str],
                  docs_by_id: dict[str, str], cache_file: Path) -> dict[tuple[int, str], float]:
    """need 중 아직 점수가 없는 (질문 번호, 문서 id) 쌍만 계산한다. 200쌍마다 진행 상황을 찍고 캐시에 저장한다."""
    todo = [p for p in need if p not in pairs]
    if not todo:
        return pairs
    from sentence_transformers import CrossEncoder
    model = CrossEncoder(RERANKER, device="cpu", max_length=1024)
    t0 = time.perf_counter()
    step = 200
    for start in range(0, len(todo), step):
        chunk = todo[start:start + step]
        scores = model.predict([(queries[qi], docs_by_id[cid]) for qi, cid in chunk], batch_size=4,
                               show_progress_bar=False)
        for p, s in zip(chunk, scores):
            pairs[p] = float(s)
        save_pairs(pairs, cache_file)
        print(f"  리랭커 {min(start + step, len(todo))}/{len(todo)}쌍, {time.perf_counter() - t0:.0f}s", flush=True)
    return pairs


# ---- 순위와 지표 ------------------------------------------------------------

def rrf(rank_a: np.ndarray, rank_b: np.ndarray) -> np.ndarray:
    """두 순위(위치 배열: 문서 i의 순위)를 RRF로 합친 점수."""
    return 1.0 / (RRF_K + rank_a) + 1.0 / (RRF_K + rank_b)


def ranks_of(scores: np.ndarray) -> np.ndarray:
    order = np.argsort(-scores, kind="stable")
    r = np.empty(len(scores), dtype=float)
    r[order] = np.arange(1, len(scores) + 1)
    return r


def top_ids(scores: np.ndarray, k: int, ids: list[str]) -> list[str]:
    return [ids[i] for i in np.argsort(-scores, kind="stable")[:k]]


def metrics(ranked: list[list[str]], gold: list[list[str]]) -> dict:
    rec, h1, rr, gold_rank = [], [], [], []
    for r, g in zip(ranked, gold):
        top = r[:TOPK]
        rec.append(len(set(top) & set(g)) / len(g))
        h1.append(1.0 if top and top[0] in g else 0.0)
        first = next((i + 1 for i, c in enumerate(top) if c in g), None)
        rr.append(1.0 / first if first else 0.0)
        pos = [i + 1 for i, c in enumerate(r) if c in g]
        gold_rank.append(pos[0] if pos else None)
    return {"recall5": round(float(np.mean(rec)), 4), "hit1": round(float(np.mean(h1)), 4),
            "mrr5": round(float(np.mean(rr)), 4), "gold_rank": gold_rank}


# ---- 실행 -------------------------------------------------------------------

def run(pool: int, skip_rerank: bool) -> dict:
    sys.stdout.reconfigure(encoding="utf-8")
    units = [json.loads(l) for l in UNITS.open(encoding="utf-8")]
    ids = [u["chunk_id"] for u in units]
    docs_by_id = {u["chunk_id"]: u["text"] for u in units}
    qs = json.loads(EVAL.read_text(encoding="utf-8"))
    queries = [q["question"] for q in qs]
    gold = [q["gold"] for q in qs]
    print(f"단위 {len(units)}개 · 질문 {len(qs)}개 · 리랭커 풀 {pool}", flush=True)

    # BM25 (참고 + 하이브리드 재료)
    bm = BM25([tokenize(u["text"]) for u in units])
    bm_scores = np.vstack([bm.scores(tokenize(q)) for q in queries])  # (질문, 문서)
    bm_rank = np.vstack([ranks_of(s) for s in bm_scores])

    # 1단계 점수 행렬: 구성별
    stage1: dict[str, np.ndarray] = {"bm25": bm_scores}
    for key, name in DENSE:
        D, Q = dense_embeddings(key, name, [u["text"] for u in units], queries)
        dense = Q @ D.T
        stage1[f"{key}|dense"] = dense
        dense_rank = np.vstack([ranks_of(s) for s in dense])
        stage1[f"{key}|hybrid"] = np.vstack([rrf(dense_rank[i], bm_rank[i]) for i in range(len(queries))])

    configs = {name: [top_ids(stage1[name][i], TOPK * 2, ids) for i in range(len(queries))] for name in stage1}
    results = {"bm25": metrics([top_ids(stage1["bm25"][i], len(ids), ids) for i in range(len(queries))], gold)}
    for name in stage1:
        if name == "bm25":
            continue
        full = [top_ids(stage1[name][i], len(ids), ids) for i in range(len(queries))]
        results[name] = metrics(full, gold)

    if not skip_rerank:
        # 리랭커 후보: 각 1단계 구성의 상위 pool개
        rerank_names = [n for n in stage1 if n != "bm25"]
        cand = {n: [top_ids(stage1[n][i], pool, ids) for i in range(len(queries))] for n in rerank_names}
        need = sorted({(i, c) for n in rerank_names for i in range(len(queries)) for c in cand[n][i]})
        print(f"리랭커 대상 쌍 {len(need)}개", flush=True)
        cache_file = CACHE / f"rerank_pool{pool}.json"
        pairs: dict[tuple[int, str], float] = {}
        if cache_file.exists():
            for k, v in json.loads(cache_file.read_text(encoding="utf-8")).items():
                qi, cid = k.split("|")
                pairs[(int(qi), cid)] = v
        pairs = rerank_scores(pairs, need, queries, docs_by_id, cache_file)
        save_pairs(pairs, cache_file)
        for n in rerank_names:
            ranked = []
            for i in range(len(queries)):
                order = sorted(cand[n][i], key=lambda c: -pairs[(i, c)])
                ranked.append(order)  # 풀 밖 문서는 뒤로 간다(지표는 상위 5개만 쓴다)
            results[f"{n}+rerank"] = metrics(ranked, gold)
            configs[f"{n}+rerank"] = [r[:TOPK] for r in ranked]

    out = {"n_units": len(units), "n_questions": len(qs), "pool": pool,
           "results": results, "questions": qs}
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


LABEL = {
    "bm25": "BM25 (참고)",
}


def label(name: str) -> str:
    if name in LABEL:
        return LABEL[name]
    key, rest = name.split("|") if "|" in name else (name, "")
    model = dict(DENSE).get(key, key)
    if "+rerank" in name:
        base = name.replace("+rerank", "")
        return f"{base.split('|')[0]} · {base.split('|')[1]} + 리랭커"
    return f"{key} · {rest}"


def build_html(out: dict) -> None:
    res = out["results"]
    order = ["bm25"] + [n for n in res if n != "bm25"]
    rows = ""
    for n in order:
        r = res[n]
        rows += (f"<tr><td class='l'>{html.escape(label(n))}</td><td>{r['recall5']:.3f}</td>"
                 f"<td>{r['hit1']:.3f}</td><td>{r['mrr5']:.3f}</td></tr>")
    head = "".join(f"<th title='{html.escape(n)}'>{html.escape(label(n))}</th>" for n in order)
    body = ""
    for i, q in enumerate(out["questions"]):
        cells = ""
        for n in order:
            g = res[n]["gold_rank"][i]
            cls = "r1" if g == 1 else ("r5" if g and g <= TOPK else "miss")
            cells += f"<td class='{cls}'>{g if g else '–'}</td>"
        body += (f"<tr><td class='l'><b>{html.escape(q['id'])}</b> {html.escape(q['question'])}"
                 f"<div class='muted'>정답: {html.escape(q['clause'])} ({q['gold'][0]})</div></td>{cells}</tr>")
    doc = f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>검색 구성 비교 · 약관 전체 조 단위</title>
<style>
  body {{ margin:0; font-family:"Noto Sans KR", system-ui, sans-serif; background:#f6f7f9; color:#1d232b; }}
  header {{ background:#fff; border-bottom:1px solid #dde1e7; padding:14px 18px; }}
  header h1 {{ font-size:17px; margin:0 0 6px; }}
  header p {{ margin:0; font-size:13px; color:#6b7480; }}
  section {{ padding:14px 18px; }}
  h2 {{ font-size:14px; margin:0 0 8px; }}
  table {{ border-collapse:collapse; background:#fff; font-size:12.5px; }}
  th, td {{ border:1px solid #dde1e7; padding:5px 8px; vertical-align:top; text-align:center; }}
  th {{ background:#fafbfc; }}
  td.l {{ text-align:left; min-width:200px; }}
  .muted {{ color:#6b7480; font-size:11.5px; }}
  td.r1 {{ background:#dcfce7; font-weight:600; }}
  td.r5 {{ background:#fef9c3; }}
  td.miss {{ background:#fee2e2; }}
  .note {{ font-size:12.5px; color:#6b7480; line-height:1.6; max-width:980px; }}
</style></head>
<body>
<header>
  <h1>검색 구성 비교 · 약관 전체 조 단위 청크</h1>
  <p>조 단위 청크 {out['n_units']}개 · 질문 {out['n_questions']}개 · 리랭커 풀 {out['pool']}개</p>
</header>
<section>
  <h2>요약</h2>
  <table>
    <tr><th>구성</th><th>Recall@5</th><th>Hit@1</th><th>MRR@5</th></tr>
    {rows}
  </table>
  <p class="note">Recall@5 = 상위 5개에 정답이 든 비율. Hit@1 = 1위가 정답인 비율. MRR@5 = 정답 순위 역수의 평균(5위 밖은 0).
  벡터 = BGE-m3-ko 또는 KURE-v1. 하이브리드 = 벡터와 BM25의 RRF(k=60). 리랭커 = bge-reranker-v2-m3로 1단계 상위 {out['pool']}개를 다시 정렬.
  e5-small은 제외했다.</p>
</section>
<section>
  <h2>질문별 정답 순위 (초록 1위, 노랑 2~5위, 빨강 6위 밖 또는 없음)</h2>
  <table>
    <tr><th>질문</th>{head}</tr>
    {body}
  </table>
</section>
</body></html>"""
    OUT_HTML.write_text(doc, encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="검색 구성 비교")
    ap.add_argument("--pool", type=int, default=10, help="리랭커 후보 수(1단계 상위 몇 개)")
    ap.add_argument("--skip-rerank", action="store_true")
    a = ap.parse_args()
    result = run(a.pool, a.skip_rerank)
    build_html(result)
    for n, r in result["results"].items():
        print(f"{label(n):<40} R@5 {r['recall5']:.3f}  H@1 {r['hit1']:.3f}  MRR@5 {r['mrr5']:.3f}")
    print(f"저장: {OUT_HTML}")
