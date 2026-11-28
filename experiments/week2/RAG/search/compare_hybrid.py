"""Vector / BM25 / Hybrid Top-5 비교 화면을 hybrid_compare.html로 저장한다.

- 질문: test_questions.json
- 같은 질문의 세 열에서 두 개 이상의 방식 Top-5에 함께 나온 청크는 같은 색으로 표시한다.
- BM25 Top-5에만 나오고 Vector·Hybrid Top-5에는 없는 청크는 점선 테두리로 강조한다.

실행: venv/bin/python experiments/week2/RAG/search/compare_hybrid.py
"""

from __future__ import annotations

import html
import json
from pathlib import Path

from search import bm25_search, hybrid_search, vector_search

HERE = Path(__file__).resolve().parent
QUESTIONS = HERE / "test_questions.json"
OUT = HERE / "hybrid_compare.html"
TOP = 5

PALETTE = ["#fde68a", "#bbf7d0", "#bfdbfe", "#fbcfe8", "#ddd6fe", "#fed7aa", "#a7f3d0", "#fecaca"]

CSS = """
body { font-family: -apple-system, "Noto Sans KR", sans-serif; margin: 24px; color: #111; background: #fafafa; }
h1 { font-size: 20px; }
.legend { font-size: 13px; color: #444; margin-bottom: 20px; line-height: 1.6; }
.legend span.box { display: inline-block; width: 14px; height: 14px; vertical-align: middle; border: 1px solid #999; margin: 0 4px 0 10px; }
.q { background: #fff; border: 1px solid #ddd; border-radius: 8px; padding: 14px 16px; margin-bottom: 22px; }
.q h2 { font-size: 16px; margin: 0 0 10px; }
.tag { font-size: 11px; padding: 2px 6px; border-radius: 4px; margin-left: 6px; vertical-align: middle; }
.tag.in { background: #dcfce7; color: #166534; }
.tag.out { background: #fee2e2; color: #991b1b; }
.grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
.col h3 { font-size: 14px; margin: 0 0 8px; padding-bottom: 4px; border-bottom: 2px solid #333; }
.item { border: 1px solid #ccc; border-radius: 6px; padding: 8px 10px; margin-bottom: 8px; font-size: 13px; line-height: 1.5; }
.item .meta { font-size: 12px; color: #555; margin-bottom: 4px; }
.item .text { white-space: pre-wrap; }
.item.bm25-only { border: 2px dashed #dc2626; background: #fff1f2; }
.badge { display: inline-block; font-size: 11px; background: #dc2626; color: #fff; padding: 1px 6px; border-radius: 4px; margin-left: 4px; }
"""


def membership(lists: dict[str, list[dict]]) -> dict[str, set[str]]:
    """chunk_id -> 그 청크가 나온 방식들의 집합."""
    mem: dict[str, set[str]] = {}
    for name, rows in lists.items():
        for r in rows:
            mem.setdefault(r["chunk_id"], set()).add(name)
    return mem


def render_item(rank: int, r: dict, color: str | None, bm25_only: bool) -> str:
    style = f' style="background:{color}"' if color else ""
    cls = "item bm25-only" if bm25_only else "item"
    badge = '<span class="badge">BM25만</span>' if bm25_only else ""
    text = html.escape(r["text"][:220]) + ("…" if len(r["text"]) > 220 else "")
    return (
        f'<div class="{cls}"{style}>'
        f'<div class="meta">{rank}위 · {html.escape(r["chunk_id"])} · p{r["page"]}'
        f' · {html.escape(r.get("clause") or "-")} · 점수 {r["score"]}{badge}</div>'
        f'<div class="text">{text}</div></div>'
    )


def main() -> None:
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    sections = []
    for q in questions:
        query = q["question"]
        vec = vector_search(query, TOP)
        bm = bm25_search(query, TOP)
        hyb = hybrid_search(query, TOP)
        lists = {"vector": vec, "bm25": bm, "hybrid": hyb}
        mem = membership(lists)

        # 여러 방식에 함께 나온 청크(Top-5 기준)에 색을 준다. 같은 청크는 세 열에서 같은 색.
        shared = [cid for cid, ms in mem.items() if len(ms) >= 2]
        color_of = {cid: PALETTE[i % len(PALETTE)] for i, cid in enumerate(shared)}

        def bm25_only(cid: str) -> bool:
            return mem[cid] == {"bm25"}

        cols = []
        for title, key in (("Vector Top-5", "vector"), ("BM25 Top-5", "bm25"), ("Hybrid Top-5 (RRF)", "hybrid")):
            items = "".join(
                render_item(i, r, color_of.get(r["chunk_id"]), bm25_only(r["chunk_id"]))
                for i, r in enumerate(lists[key], start=1)
            )
            if not lists[key]:
                items = '<div class="item">결과 없음</div>'
            cols.append(f'<div class="col"><h3>{title}</h3>{items}</div>')

        tag_cls, tag_txt = ("in", "정책 내 질문") if q.get("in_policy") else ("out", "정책 외 질문")
        sections.append(
            f'<section class="q"><h2>{html.escape(q["id"])}. {html.escape(query)}'
            f'<span class="tag {tag_cls}">{tag_txt}</span></h2>'
            f'<div class="grid">{"".join(cols)}</div></section>'
        )

    legend = (
        '<div class="legend">'
        '같은 색 = 두 개 이상의 방식 Top-5에 함께 나온 청크'
        '<span class="box" style="background:#fde68a"></span>'
        '<span class="box" style="background:#bbf7d0"></span> 등 (색은 청크마다 다름)<br>'
        '빨간 점선 = BM25 Top-5에만 나온 청크 (Vector·Hybrid Top-5에는 없음)<br>'
        f'Vector: 임베딩 코사인 유사도 · BM25: kiwipiepy 내용어 토큰 + BM25Okapi · '
        f'Hybrid: BM25 Top-20 + Vector Top-20을 RRF(k=60)로 합친 Top-5'
        '</div>'
    )
    page = (
        '<!doctype html><html lang="ko"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>Vector / BM25 / Hybrid 비교</title><style>{CSS}</style></head><body>'
        '<h1>Vector / BM25 / Hybrid 검색 비교 (Top-5)</h1>'
        f'{legend}{"".join(sections)}</body></html>'
    )
    OUT.write_text(page, encoding="utf-8")
    print(f"저장: {OUT} (질문 {len(questions)}개)")


if __name__ == "__main__":
    main()
