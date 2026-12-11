"""test_questions.json 10개에 answer()로 답하고 answer_review.html로 저장한다.

표시: 질문 · 답변 · 인용한 쪽/조항 · 근거 문장(quote) · quote 검사 결과 · 보류 여부.

실행(프로젝트 venv):
    venv/bin/python experiments/week2/RAG_work/search_demo/answer_review.py
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path

from answer import RERANK_THRESHOLD, answer

HERE = Path(__file__).resolve().parent
QUESTIONS = HERE / "test_questions.json"
OUT = HERE / "answer_review.html"
MARK = {True: "<span class='ok'>✓</span>", False: "<span class='ng'>✗</span>"}


def cit_rows(res: dict) -> str:
    if not res["citations"]:
        return "<div class='muted'>인용 없음</div>"
    checks = {i["number"]: i for i in res["checks"]["items"]}
    rows = ""
    for c in res["citations"]:
        ck = checks.get(c["number"], {})
        rows += (f"<tr><td>[{c['number']}]</td><td>p.{c['page']}</td><td class='l'>{html.escape(c['clause'])}</td>"
                 f"<td class='l'><pre>{html.escape(c['quote'])}</pre></td>"
                 f"<td>{MARK[bool(ck.get('quote_ok'))]}</td><td>{MARK[bool(ck.get('meta_ok'))]}</td></tr>")
    return ("<table><tr><th>번호</th><th>쪽</th><th>조항</th><th>근거 문장(quote)</th>"
            f"<th>quote 본문 일치</th><th>쪽·조항 일치</th></tr>{rows}</table>")


def card(q: dict, res: dict) -> str:
    chk = res["checks"]
    verdict = "보류" if res["refused"] else "답변"
    expect = "약관 내" if q["in_policy"] else "약관 외"
    retrieved = ", ".join(f"{r['chunk_id']}({r['score']:.2f})" for r in res["retrieved"]) or "없음"
    return (
        f"<article class='q'><h2>{html.escape(q['id'])} · {html.escape(q['question'])} "
        f"<span class='tag'>{expect}</span> <span class='tag {verdict}'>{verdict}</span></h2>"
        f"<div class='ans'>{html.escape(res['answer'])}</div>"
        f"{cit_rows(res)}"
        f"<div class='checks'>quote 본문 일치: {MARK[chk['all_quotes_ok']]} · 쪽·조항 일치: {MARK[chk['all_meta_ok']]} · "
        f"답변의 [번호]와 인용 번호 일치: {MARK[chk['markers_match']]}</div>"
        f"<div class='muted'>검색 청크(리랭커 점수 ≥ {RERANK_THRESHOLD}): {html.escape(retrieved)}</div>"
        f"</article>"
    )


def run() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    qs = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    cards, summary = "", []
    for q in qs:
        res = answer(q["question"])
        cards += card(q, res)
        ok_quotes = res["checks"]["all_quotes_ok"]
        summary.append((q["id"], q["in_policy"], res["refused"], ok_quotes))
        print(f"{q['id']} 보류={res['refused']} quote={ok_quotes}", flush=True)

    refused_out = sum(1 for _, inp, rf, _ in summary if not inp and rf)
    answered_in = sum(1 for _, inp, rf, _ in summary if inp and not rf)
    n_out = sum(1 for _, inp, _, _ in summary if not inp)
    n_in = sum(1 for _, inp, _, _ in summary if inp)
    quote_fail = sum(1 for *_, ok in summary if not ok)
    doc = f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>약관 답변 검토</title>
<style>
  body {{ margin:0; font-family:"Noto Sans KR", system-ui, sans-serif; background:#f6f7f9; color:#1d232b; }}
  header {{ background:#fff; border-bottom:1px solid #dde1e7; padding:14px 18px; }}
  header h1 {{ font-size:17px; margin:0 0 6px; }}
  header p {{ margin:0; font-size:13px; color:#6b7480; line-height:1.6; }}
  .q {{ background:#fff; border:1px solid #dde1e7; border-radius:8px; margin:14px 18px; padding:12px 14px; }}
  .q h2 {{ font-size:14px; margin:0 0 8px; }}
  .tag {{ font-size:11px; color:#6b7480; border:1px solid #dde1e7; border-radius:10px; padding:1px 7px; margin-left:4px; }}
  .tag.보류 {{ color:#b45309; border-color:#f59e0b; }}
  .tag.답변 {{ color:#15803d; border-color:#86efac; }}
  .ans {{ font-size:13.5px; line-height:1.7; white-space:pre-wrap; background:#fafbfc; border:1px solid #eef0f3; border-radius:6px; padding:10px; margin-bottom:8px; }}
  table {{ border-collapse:collapse; width:100%; font-size:12.5px; margin-bottom:6px; }}
  th, td {{ border:1px solid #e5e7eb; padding:5px 7px; text-align:center; vertical-align:top; }}
  td.l {{ text-align:left; }}
  td pre {{ margin:0; white-space:pre-wrap; word-break:break-word; font-family:ui-monospace,"D2Coding",monospace; font-size:12px; text-align:left; }}
  .ok {{ color:#15803d; font-weight:700; }} .ng {{ color:#b91c1c; font-weight:700; }}
  .checks {{ font-size:12.5px; margin:4px 0; }}
  .muted {{ color:#6b7480; font-size:12px; }}
  .sum {{ padding:0 18px; font-size:13px; line-height:1.7; }}
</style></head>
<body>
<header>
  <h1>약관 답변 검토 · test_questions.json {len(qs)}개</h1>
  <p>검색: retrieve(벡터 Top-20 + BM25 Top-20 → RRF → 리랭커 dragonkue/bge-reranker-v2-m3-ko Top-5). 리랭커 점수 {RERANK_THRESHOLD} 미만 청크는 뺐다.
  답변: claude-haiku-5-5, 구조화 출력(도구 스키마). 인용 검사는 코드로 한다.</p>
</header>
<div class="sum">
  약관 내 질문 {n_in}개 중 답변 {answered_in}개 · 약관 외 질문 {n_out}개 중 보류 {refused_out}개 · quote 검사 실패 질문 {quote_fail}개
</div>
{cards}
</body></html>"""
    OUT.write_text(doc, encoding="utf-8")
    print(f"저장: {OUT}")


if __name__ == "__main__":
    run()
