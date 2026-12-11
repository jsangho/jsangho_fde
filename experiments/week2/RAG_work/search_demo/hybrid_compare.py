"""벡터 / BM25 / 하이브리드(RRF k=60) Top-5를 질문마다 3열로 비교해 hybrid_compare.html로 저장한다.

색 규칙
- 여러 열(방식)에 함께 나온 청크는 청크마다 정해진 같은 색으로 표시한다.
- BM25 Top-5에만 나온 청크(벡터·하이브리드 Top-5에는 없음)는 주황색 강조로 표시한다.

실행(프로젝트 venv):
    venv/bin/python experiments/week2/RAG_work/search_demo/hybrid_compare.py
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path

from search import bm25_search, hybrid_search, vector_search

HERE = Path(__file__).resolve().parent
QUESTIONS = HERE / "test_questions.json"
OUT = HERE / "hybrid_compare.html"
TOPK = 5
PALETTE = ["#dbeafe", "#dcfce7", "#fae8ff", "#fef3c7", "#e0e7ff", "#ccfbf1", "#fce7f3", "#e2e8f0"]


def chunk_colors(lists: dict[str, list[dict]]) -> dict[str, str]:
    """여러 열에 함께 나온 청크에 같은 색을 준다. 한 열에만 나온 청크는 색을 주지 않는다."""
    count: dict[str, int] = {}
    for rows in lists.values():
        for r in rows:
            count[r["chunk_id"]] = count.get(r["chunk_id"], 0) + 1
    shared = sorted(cid for cid, n in count.items() if n >= 2)
    return {cid: PALETTE[i % len(PALETTE)] for i, cid in enumerate(shared)}


def column(title: str, rows: list[dict], colors: dict[str, str], bm25_only: set[str]) -> str:
    if not rows:
        return f"<section class='col'><h3>{html.escape(title)}</h3><div class='empty'>결과 없음</div></section>"
    cards = ""
    for i, r in enumerate(rows, 1):
        cls = []
        style = ""
        if r["chunk_id"] in bm25_only:
            cls.append("bm25only")
        if r["chunk_id"] in colors:
            style = f" style='background:{colors[r['chunk_id']]}'"
        cards += (f"<div class='card {' '.join(cls)}'{style}>"
                  f"<div class='meta'><b>#{i}</b> {html.escape(r['chunk_id'])} · 쪽 {r['page']} · "
                  f"조항 {html.escape(r['clause'] or '(없음)')} · 점수 {r['score']}</div>"
                  f"<pre>{html.escape(r['text'])}</pre></div>")
    return f"<section class='col'><h3>{html.escape(title)}</h3>{cards}</section>"


def build() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    qs = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    blocks = ""
    stats = {"shared": 0, "bm25_only": 0}
    for q in qs:
        lists = {
            "vector": vector_search(q["question"], TOPK),
            "bm25": bm25_search(q["question"], TOPK),
            "hybrid": hybrid_search(q["question"], TOPK),
        }
        vec_ids = {r["chunk_id"] for r in lists["vector"]}
        hyb_ids = {r["chunk_id"] for r in lists["hybrid"]}
        bm25_only = {r["chunk_id"] for r in lists["bm25"]} - vec_ids - hyb_ids
        colors = chunk_colors(lists)
        stats["shared"] += len(colors)
        stats["bm25_only"] += len(bm25_only)
        tag = "약관 내" if q["in_policy"] else "약관 외"
        blocks += (f"<article class='q'><h2>{html.escape(q['id'])} · {html.escape(q['question'])} "
                   f"<span class='tag'>{tag}</span></h2><div class='cols'>"
                   + column("Vector Top-5", lists["vector"], colors, bm25_only)
                   + column("BM25 Top-5", lists["bm25"], colors, bm25_only)
                   + column("Hybrid (RRF k=60) Top-5", lists["hybrid"], colors, bm25_only)
                   + "</div></article>")
        print(f"{q['id']} 완료", flush=True)

    doc = f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>벡터 · BM25 · 하이브리드 비교</title>
<style>
  body {{ margin:0; font-family:"Noto Sans KR", system-ui, sans-serif; background:#f6f7f9; color:#1d232b; }}
  header {{ background:#fff; border-bottom:1px solid #dde1e7; padding:14px 18px; }}
  header h1 {{ font-size:17px; margin:0 0 6px; }}
  header p {{ margin:0; font-size:13px; color:#6b7480; line-height:1.6; }}
  .q {{ background:#fff; border:1px solid #dde1e7; border-radius:8px; margin:14px 18px; padding:12px 14px; }}
  .q h2 {{ font-size:14px; margin:0 0 10px; }}
  .tag {{ font-size:11px; color:#6b7480; border:1px solid #dde1e7; border-radius:10px; padding:1px 7px; margin-left:6px; }}
  .cols {{ display:grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap:12px; }}
  .col h3 {{ font-size:12.5px; margin:0 0 6px; color:#374151; }}
  .card {{ border:1px solid #e5e7eb; border-radius:6px; padding:6px 8px; margin-bottom:6px; }}
  .card.bm25only {{ border:2px solid #ea580c; background:#fff7ed; }}
  .meta {{ font-size:11.5px; color:#4b5563; margin-bottom:3px; }}
  pre {{ margin:0; white-space:pre-wrap; word-break:break-word; font-size:12px; line-height:1.5;
        font-family:ui-monospace,"D2Coding",monospace; max-height:180px; overflow:auto; }}
  .empty {{ color:#6b7480; font-size:12px; }}
  .legend {{ display:flex; gap:10px; flex-wrap:wrap; align-items:center; font-size:12px; margin-top:8px; }}
  .sw {{ display:inline-block; width:14px; height:14px; border-radius:3px; vertical-align:middle; border:1px solid #cbd5e1; }}
  @media (max-width:1000px) {{ .cols {{ grid-template-columns:1fr; }} }}
</style></head>
<body>
<header>
  <h1>벡터 · BM25 · 하이브리드 Top-5 비교</h1>
  <p>질문 {len(qs)}개 · 하이브리드 = 벡터 Top-20과 BM25 Top-20을 RRF(k=60)로 합친 뒤 상위 5개.
  BM25 토큰은 kiwipiepy 내용어(명사·동사/형용사 어간·외국어·숫자·어근). 조사와 어미는 뺐다.</p>
  <div class="legend">
    <span><span class="sw" style="background:#dbeafe"></span> 여러 열에 함께 나온 청크(같은 색 = 같은 청크)</span>
    <span><span class="sw" style="background:#fff7ed;border:2px solid #ea580c"></span> BM25 Top-5에만 나온 청크</span>
  </div>
</header>
{blocks}
</body></html>"""
    OUT.write_text(doc, encoding="utf-8")
    print(f"저장: {OUT} · 여러 열 공통 청크 {stats['shared']}개 · BM25에만 나온 청크 {stats['bm25_only']}개")


if __name__ == "__main__":
    build()
