"""Vector / Hybrid / Hybrid+Rerank 비교 → rerank_compare.html

- 질문마다 세 전략 Top-5를 나란히 보여 준다.
- 순위 변화 표시: Hybrid 열은 벡터 Top-20 안의 순위와 비교(↑ 올라감, ↓ 내려감, 신규 = 벡터 Top-20 밖).
  Hybrid+Rerank 열은 hybrid 후보 Top-20 안의 순위와 비교.
- 질문당 평균 검색 시간(ms)을 전략별로 잰다. 첫 호출의 모델 로딩은 측정에서 뺀다.
- 리랭커 1위 점수를 질문별 막대그래프(SVG)로 보여 준다.

실행(프로젝트 venv):
    venv/bin/python experiments/week2/RAG_work/search_demo/rerank_compare.py
"""

from __future__ import annotations

import html
import json
import statistics
import sys
import time
from pathlib import Path

from search import CANDIDATES, hybrid_pool, hybrid_search, retrieve, vector_search

HERE = Path(__file__).resolve().parent
QUESTIONS = HERE / "test_questions.json"
OUT = HERE / "rerank_compare.html"
TOPK = 5


def timed(fn, q: str):
    t0 = time.perf_counter()
    out = fn(q, TOPK)
    return out, (time.perf_counter() - t0) * 1000


def arrow(rank: int, prev_rank: int | None) -> str:
    if prev_rank is None:
        return "<span class='new'>신규</span>"
    if rank < prev_rank:
        return f"<span class='up'>↑{prev_rank - rank}</span>"
    if rank > prev_rank:
        return f"<span class='down'>↓{rank - prev_rank}</span>"
    return "<span class='same'>=</span>"


def card(i: int, r: dict, badge: str, score_label: str) -> str:
    return (f"<div class='card'><div class='meta'><b>#{i}</b> {badge} {html.escape(r['chunk_id'])} · 쪽 {r['page']} · "
            f"조항 {html.escape(r['clause'] or '(없음)')} · {score_label} {r['score']}</div>"
            f"<pre>{html.escape(r['text'])}</pre></div>")


def bar_chart(items: list[tuple[str, float, bool]]) -> str:
    """질문별 리랭커 1위 점수 막대. items: (라벨, 점수, 약관 내 여부)."""
    w, h, pad_l, pad_b = 720, 260, 44, 46
    n = len(items)
    bw = (w - pad_l - 10) / max(n, 1)
    ymax = 1.0
    bars = ""
    for i, (label, s, inp) in enumerate(items):
        x = pad_l + i * bw + bw * 0.15
        bh = max(0.0, min(s, ymax)) / ymax * (h - pad_b - 20)
        y = h - pad_b - bh
        color = "#2563eb" if inp else "#f59e0b"
        bars += (f"<rect x='{x:.1f}' y='{y:.1f}' width='{bw * 0.7:.1f}' height='{bh:.1f}' fill='{color}'>"
                 f"<title>{html.escape(label)}: {s:.4f}</title></rect>"
                 f"<text x='{x + bw * 0.35:.1f}' y='{y - 4:.1f}' font-size='10' text-anchor='middle'>{s:.2f}</text>"
                 f"<text x='{x + bw * 0.35:.1f}' y='{h - pad_b + 14}' font-size='10' text-anchor='middle'>{html.escape(label)}</text>")
    grid = ""
    for v in (0, 0.25, 0.5, 0.75, 1.0):
        y = h - pad_b - v / ymax * (h - pad_b - 20)
        grid += (f"<line x1='{pad_l}' x2='{w - 10}' y1='{y:.1f}' y2='{y:.1f}' stroke='#e5e7eb'/>"
                 f"<text x='{pad_l - 6}' y='{y + 3:.1f}' font-size='10' text-anchor='end'>{v:.2f}</text>")
    return (f"<svg viewBox='0 0 {w} {h}' width='100%' role='img' aria-label='리랭커 1위 점수'>"
            f"{grid}{bars}"
            f"<text x='{pad_l}' y='12' font-size='11' fill='#4b5563'>파란색 = 약관 내 질문, 주황색 = 약관 외 질문</text></svg>")


def run() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    qs = json.loads(QUESTIONS.read_text(encoding="utf-8"))

    # 모델 로딩을 측정에서 빼려고 한 번 미리 돌린다.
    retrieve(qs[0]["question"], TOPK)
    hybrid_search(qs[0]["question"], TOPK)
    vector_search(qs[0]["question"], TOPK)

    times = {"Vector": [], "Hybrid": [], "Hybrid+Rerank": []}
    blocks, chart_items = "", []
    for q in qs:
        text = q["question"]
        v, tv = timed(vector_search, text)
        h, th = timed(hybrid_search, text)
        rr, trr = timed(retrieve, text)
        times["Vector"].append(tv)
        times["Hybrid"].append(th)
        times["Hybrid+Rerank"].append(trr)

        # 순위 변화 계산용 (검색 시간 측정과 분리)
        v20 = [r["chunk_id"] for r in vector_search(text, CANDIDATES)]
        pool = [r["chunk_id"] for r in hybrid_pool(text, CANDIDATES)]
        v_rank = {c: i + 1 for i, c in enumerate(v20)}
        p_rank = {c: i + 1 for i, c in enumerate(pool)}

        col_v = "".join(card(i, r, "", "유사도") for i, r in enumerate(v, 1))
        col_h = "".join(card(i, r, arrow(i, v_rank.get(r["chunk_id"])), "RRF") for i, r in enumerate(h, 1))
        col_r = "".join(card(i, r, arrow(i, p_rank.get(r["chunk_id"])), "리랭커") for i, r in enumerate(rr, 1))
        tag = "약관 내" if q["in_policy"] else "약관 외"
        blocks += (f"<article class='q'><h2>{html.escape(q['id'])} · {html.escape(text)} "
                   f"<span class='tag'>{tag}</span></h2><div class='cols'>"
                   f"<section class='col'><h3>Vector Top-5</h3>{col_v}</section>"
                   f"<section class='col'><h3>Hybrid Top-5 <small>(화살표: 벡터 Top-20 대비)</small></h3>{col_h}</section>"
                   f"<section class='col'><h3>Hybrid+Rerank Top-5 <small>(화살표: 하이브리드 후보 대비)</small></h3>{col_r}</section>"
                   f"</div></article>")
        chart_items.append((q["id"], rr[0]["score"] if rr else 0.0, q["in_policy"]))
        print(f"{q['id']}: vector {tv:.0f}ms · hybrid {th:.0f}ms · rerank {trr:.0f}ms", flush=True)

    avg = {k: statistics.mean(v) for k, v in times.items()}
    rows = "".join(f"<tr><td>{k}</td><td>{avg[k]:.0f}</td></tr>" for k in times)
    doc = f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Vector · Hybrid · Hybrid+Rerank 비교</title>
<style>
  body {{ margin:0; font-family:"Noto Sans KR", system-ui, sans-serif; background:#f6f7f9; color:#1d232b; }}
  header {{ background:#fff; border-bottom:1px solid #dde1e7; padding:14px 18px; }}
  header h1 {{ font-size:17px; margin:0 0 6px; }}
  header p {{ margin:0; font-size:13px; color:#6b7480; line-height:1.6; }}
  section.top {{ padding:14px 18px; display:grid; grid-template-columns: 340px minmax(0,1fr); gap:16px; align-items:start; }}
  .panel {{ background:#fff; border:1px solid #dde1e7; border-radius:8px; padding:12px 14px; }}
  .panel h2 {{ font-size:14px; margin:0 0 8px; }}
  table {{ border-collapse:collapse; font-size:13px; width:100%; }}
  th, td {{ border:1px solid #dde1e7; padding:5px 8px; text-align:center; }}
  .q {{ background:#fff; border:1px solid #dde1e7; border-radius:8px; margin:14px 18px; padding:12px 14px; }}
  .q h2 {{ font-size:14px; margin:0 0 10px; }}
  .tag {{ font-size:11px; color:#6b7480; border:1px solid #dde1e7; border-radius:10px; padding:1px 7px; margin-left:6px; }}
  .cols {{ display:grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap:12px; }}
  .col h3 {{ font-size:12.5px; margin:0 0 6px; color:#374151; }}
  .col small {{ color:#6b7480; font-weight:normal; }}
  .card {{ border:1px solid #e5e7eb; border-radius:6px; padding:6px 8px; margin-bottom:6px; }}
  .meta {{ font-size:11.5px; color:#4b5563; margin-bottom:3px; }}
  pre {{ margin:0; white-space:pre-wrap; word-break:break-word; font-size:12px; line-height:1.5;
        font-family:ui-monospace,"D2Coding",monospace; max-height:170px; overflow:auto; }}
  .up {{ color:#15803d; font-weight:600; }} .down {{ color:#b91c1c; font-weight:600; }}
  .same {{ color:#6b7480; }} .new {{ color:#7c3aed; font-weight:600; }}
  @media (max-width:1000px) {{ section.top, .cols {{ grid-template-columns:1fr; }} }}
</style></head>
<body>
<header>
  <h1>Vector · Hybrid · Hybrid+Rerank 비교</h1>
  <p>질문 {len(qs)}개 · 리랭커 dragonkue/bge-reranker-v2-m3-ko (CPU) · Hybrid 후보 {CANDIDATES}개를 리랭커로 다시 채점해 Top-5 선택.
  화살표: ↑ 순위가 올라감, ↓ 내려감, 신규 = 기준 목록(벡터 Top-20 또는 하이브리드 후보) 밖.</p>
</header>
<section class="top">
  <div class="panel">
    <h2>질문당 평균 검색 시간</h2>
    <table><tr><th>전략</th><th>평균 (ms)</th></tr>{rows}</table>
  </div>
  <div class="panel">
    <h2>리랭커 1위 점수 (질문별)</h2>
    {bar_chart(chart_items)}
  </div>
</section>
{blocks}
</body></html>"""
    OUT.write_text(doc, encoding="utf-8")
    print(f"저장: {OUT}")
    for k in times:
        print(f"{k}: 평균 {avg[k]:.0f} ms")


if __name__ == "__main__":
    run()
