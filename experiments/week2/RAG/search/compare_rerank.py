"""Vector / Hybrid / Hybrid+Rerank 비교 화면을 rerank_compare.html로 저장한다.

- 질문: test_questions.json
- 질문당 평균 검색 시간(초): 각 전략의 Top-5 검색 호출 시간. 모델 로딩은 첫 호출 전에 끝낸다.
- 질문마다 세 전략 Top-5를 나란히 보여 준다.
  화살표는 바로 앞 열 기준 순위 변화다(Vector→Hybrid, Hybrid→Hybrid+Rerank).
  앞 열의 Top-20에 없던 청크는 NEW로 표시한다.
- 리랭커 1위 점수 분포를 막대그래프로 보여 준다.

실행: venv/bin/python experiments/week2/RAG/search/compare_rerank.py
"""

from __future__ import annotations

import html
import json
import statistics
import time
from pathlib import Path

from search import hybrid_search, retrieve, vector_search

HERE = Path(__file__).resolve().parent
QUESTIONS = HERE / "test_questions.json"
OUT = HERE / "rerank_compare.html"
TOP = 5
POOL = 20

CSS = """
body { font-family: -apple-system, "Noto Sans KR", sans-serif; margin: 24px; color: #111; background: #fafafa; }
h1 { font-size: 20px; }
h2 { font-size: 16px; margin: 0 0 10px; }
.note { font-size: 13px; color: #444; line-height: 1.6; margin-bottom: 18px; }
table.sum { border-collapse: collapse; background: #fff; font-size: 14px; margin-bottom: 22px; }
table.sum td, table.sum th { border: 1px solid #ddd; padding: 6px 12px; text-align: right; }
table.sum th:first-child, table.sum td:first-child { text-align: left; }
.chart { background: #fff; border: 1px solid #ddd; border-radius: 8px; padding: 14px 16px; margin-bottom: 22px; }
.q { background: #fff; border: 1px solid #ddd; border-radius: 8px; padding: 14px 16px; margin-bottom: 22px; }
.tag { font-size: 11px; padding: 2px 6px; border-radius: 4px; margin-left: 6px; vertical-align: middle; }
.tag.in { background: #dcfce7; color: #166534; }
.tag.out { background: #fee2e2; color: #991b1b; }
.grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
.col h3 { font-size: 14px; margin: 0 0 8px; padding-bottom: 4px; border-bottom: 2px solid #333; }
.item { border: 1px solid #ccc; border-radius: 6px; padding: 8px 10px; margin-bottom: 8px; font-size: 13px; line-height: 1.5; }
.item .meta { font-size: 12px; color: #555; margin-bottom: 4px; }
.item .text { white-space: pre-wrap; }
.up { color: #15803d; font-weight: 600; }
.down { color: #dc2626; font-weight: 600; }
.new { color: #7c3aed; font-weight: 600; }
.same { color: #888; }
"""


def move(rank: int, cid: str, prev_ranks: dict[str, int]) -> str:
    """바로 앞 열의 순위(prev_ranks)와 비교한 변화 표시."""
    if cid not in prev_ranks:
        return '<span class="new">NEW</span>'
    diff = prev_ranks[cid] - rank  # 양수면 올라감
    if diff > 0:
        return f'<span class="up">↑{diff}</span>'
    if diff < 0:
        return f'<span class="down">↓{-diff}</span>'
    return '<span class="same">–</span>'


def render_col(title: str, rows: list[dict], prev_ranks: dict[str, int] | None, unit: str) -> str:
    items = []
    for i, r in enumerate(rows, start=1):
        change = "" if prev_ranks is None else f" · {move(i, r['chunk_id'], prev_ranks)}"
        text = html.escape(r["text"][:200]) + ("…" if len(r["text"]) > 200 else "")
        items.append(
            f'<div class="item"><div class="meta">{i}위{change} · {html.escape(r["chunk_id"])}'
            f' · p{r["page"]} · {html.escape(r.get("clause") or "-")}'
            f' · {unit} {r["score"]}</div><div class="text">{text}</div></div>'
        )
    return f'<div class="col"><h3>{title}</h3>{"".join(items)}</div>'


def bar_chart(items: list[tuple[str, float, bool]]) -> str:
    """items: (라벨, 리랭커 1위 점수, 정책 내 여부). 가로 막대 SVG."""
    if not items:
        return ""
    label_w, bar_area, row_h = 230, 420, 22
    lo = min(0.0, min(v for _, v, _ in items))
    hi = max(0.0, max(v for _, v, _ in items))
    span = (hi - lo) or 1.0
    zero_x = label_w + (0 - lo) / span * bar_area
    height = row_h * len(items) + 30
    width = label_w + bar_area + 70
    rows = []
    for i, (label, v, in_policy) in enumerate(items):
        y = 20 + i * row_h
        x_v = label_w + (v - lo) / span * bar_area
        x0, x1 = (min(zero_x, x_v), max(zero_x, x_v))
        color = "#16a34a" if in_policy else "#dc2626"
        rows.append(
            f'<text x="{label_w - 8}" y="{y + 14}" font-size="12" text-anchor="end">{html.escape(label)}</text>'
            f'<rect x="{x0:.1f}" y="{y + 3}" width="{max(x1 - x0, 1):.1f}" height="14" fill="{color}"/>'
            f'<text x="{x_v + (6 if v >= 0 else -6):.1f}" y="{y + 14}" font-size="11" '
            f'text-anchor="{"start" if v >= 0 else "end"}">{v:.2f}</text>'
        )
    axis = f'<line x1="{zero_x:.1f}" y1="14" x2="{zero_x:.1f}" y2="{height - 8}" stroke="#333"/>'
    return (
        '<div class="chart"><h2>리랭커 1위 점수 분포</h2>'
        '<div style="font-size:12px;color:#555;margin-bottom:6px">'
        '초록 = 정책 내 질문, 빨강 = 정책 외 질문 (정책 외는 점수가 낮아야 정상)</div>'
        f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">'
        f'{axis}{"".join(rows)}</svg></div>'
    )


def main() -> None:
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))

    # 모델 로딩과 첫 실행의 캐시 준비 비용이 한 전략의 시간에만 몰리지 않도록,
    # 세 전략을 모든 질문에 대해 시간 재지 않고 한 번씩 먼저 돌린다.
    for q in questions:
        vector_search(q["question"], TOP)
        hybrid_search(q["question"], TOP)
        retrieve(q["question"], TOP)

    times = {"Vector": [], "Hybrid": [], "Hybrid+Rerank": []}
    sections, labels = [], []
    for q in questions:
        query = q["question"]

        t0 = time.perf_counter(); vec = vector_search(query, TOP); times["Vector"].append(time.perf_counter() - t0)
        t0 = time.perf_counter(); hyb = hybrid_search(query, TOP); times["Hybrid"].append(time.perf_counter() - t0)
        t0 = time.perf_counter(); rr = retrieve(query, TOP); times["Hybrid+Rerank"].append(time.perf_counter() - t0)

        # 순위 변화 기준: 앞 열의 Top-20 순위(표시 시간에는 넣지 않는다)
        vec20 = {r["chunk_id"]: i for i, r in enumerate(vector_search(query, POOL), start=1)}
        hyb20 = {r["chunk_id"]: i for i, r in enumerate(hybrid_search(query, POOL), start=1)}

        grid = "".join([
            render_col("Vector Top-5", vec, None, "코사인"),
            render_col("Hybrid Top-5 (RRF)", hyb, vec20, "RRF"),
            render_col("Hybrid+Rerank Top-5", rr, hyb20, "리랭커"),
        ])
        tag_cls, tag_txt = ("in", "정책 내 질문") if q.get("in_policy") else ("out", "정책 외 질문")
        sections.append(
            f'<section class="q"><h2>{html.escape(q["id"])}. {html.escape(query)}'
            f'<span class="tag {tag_cls}">{tag_txt}</span></h2>'
            f'<div class="grid">{grid}</div></section>'
        )
        if rr:
            labels.append((f'{q["id"]} {query[:16]}', rr[0]["score"], bool(q.get("in_policy"))))

    summary_rows = "".join(
        f'<tr><td>{name}</td><td>{statistics.mean(v):.3f}</td><td>{max(v):.3f}</td></tr>'
        for name, v in times.items()
    )
    summary = (
        '<table class="sum"><tr><th>전략</th><th>질문당 평균 시간 (초)</th><th>최대 (초)</th></tr>'
        f'{summary_rows}</table>'
    )
    note = (
        '<div class="note">'
        f'질문 {len(questions)}개, 각 전략 Top-{TOP}. 시간은 검색 함수 호출 한 번의 벽시계 시간이며 모델 로딩은 제외했다. '
        '화살표: 바로 앞 열 대비 순위 변화(↑ 올라감, ↓ 내려감, NEW 앞 열 Top-20에 없음). '
        'Hybrid는 RRF 점수, Hybrid+Rerank는 cross-encoder 점수라 열끼리 점수는 직접 비교할 수 없다.'
        '</div>'
    )
    page = (
        '<!doctype html><html lang="ko"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>Vector / Hybrid / Hybrid+Rerank 비교</title><style>{CSS}</style></head><body>'
        '<h1>Vector / Hybrid / Hybrid+Rerank 비교</h1>'
        f'{note}{summary}{bar_chart(labels)}{"".join(sections)}</body></html>'
    )
    OUT.write_text(page, encoding="utf-8")
    print(f"저장: {OUT}")
    for name, v in times.items():
        print(f"{name}: 평균 {statistics.mean(v):.3f}s")


if __name__ == "__main__":
    main()
