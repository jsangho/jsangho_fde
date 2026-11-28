"""test_questions.json 10개를 answer()로 답하고 answer_review.html로 저장한다.

화면: 질문 · 답변 · 인용한 쪽/조항 · 근거 문장 · quote 검사 결과.
실행: venv/bin/python experiments/week2/RAG/search/answer_review.py
"""

from __future__ import annotations

import html
import json
from pathlib import Path

from answer import answer

HERE = Path(__file__).resolve().parent
QUESTIONS = HERE / "test_questions.json"
OUT = HERE / "answer_review.html"

CSS = """
body { font-family: -apple-system, "Noto Sans KR", sans-serif; margin: 24px; color: #111; background: #fafafa; }
h1 { font-size: 20px; }
.note { font-size: 13px; color: #444; line-height: 1.6; margin-bottom: 18px; }
.q { background: #fff; border: 1px solid #ddd; border-radius: 8px; padding: 14px 16px; margin-bottom: 18px; }
.q h2 { font-size: 16px; margin: 0 0 8px; }
.tag { font-size: 11px; padding: 2px 6px; border-radius: 4px; margin-left: 6px; vertical-align: middle; }
.tag.in { background: #dcfce7; color: #166534; }
.tag.out { background: #fee2e2; color: #991b1b; }
.tag.hold { background: #e5e7eb; color: #374151; }
.ans { white-space: pre-wrap; font-size: 14px; line-height: 1.6; margin: 8px 0 12px; }
table { border-collapse: collapse; width: 100%; font-size: 13px; }
th, td { border: 1px solid #ddd; padding: 6px 8px; text-align: left; vertical-align: top; }
th { background: #f3f4f6; }
.ok { color: #15803d; font-weight: 600; }
.fail { color: #dc2626; font-weight: 600; }
.quote { white-space: pre-wrap; }
"""


def render(q: dict, r: dict) -> str:
    if r["held"]:
        tag = '<span class="tag hold">보류</span>'
    elif q.get("in_policy"):
        tag = '<span class="tag in">정책 내 질문</span>'
    else:
        tag = '<span class="tag out">정책 외 질문</span>'

    if r["citations"]:
        rows = "".join(
            f"<tr><td>[{c['n']}]</td><td>p.{c['page']}</td><td>{html.escape(c['clause'] or '-')}</td>"
            f"<td class=\"quote\">{html.escape(c['quote'])}</td>"
            f"<td class=\"{'ok' if c['quote_ok'] else 'fail'}\">{'통과' if c['quote_ok'] else '실패'}</td></tr>"
            for c in r["citations"]
        )
        cite_table = (
            "<table><tr><th>번호</th><th>쪽</th><th>조항</th><th>근거 문장(quote)</th><th>quote 검사</th></tr>"
            f"{rows}</table>"
        )
    else:
        cite_table = "<div class=\"note\">인용 없음 (보류)</div>"

    dropped = f' · 번호 오류로 버린 인용 {r["dropped"]}개' if r.get("dropped") else ""
    kept = [f"[{i}] p.{ch['page']} {ch['clause'] or '-'} ({ch['score']:.2f})" for i, ch in enumerate(r["retrieved"], start=1)]
    retrieved = "<br>".join(html.escape(k) for k in kept) or "모델에 넘긴 청크 없음 (점수 필터로 전부 제외)"

    return (
        f'<section class="q"><h2>{html.escape(q["id"])}. {html.escape(q["question"])}{tag}</h2>'
        f'<div class="ans">{html.escape(r["answer"])}</div>'
        f"{cite_table}"
        f'<div class="note">모델에 넘긴 청크(리랭커 점수 필터 후): {retrieved}{dropped}</div>'
        "</section>"
    )


def main() -> None:
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    sections = []
    summary = {"ok": 0, "fail": 0, "held": 0}
    for q in questions:
        r = answer(q["question"])
        for c in r["citations"]:
            summary["ok" if c["quote_ok"] else "fail"] += 1
        if r["held"]:
            summary["held"] += 1
        sections.append(render(q, r))
        print(q["id"], "보류" if r["held"] else f"인용 {len(r['citations'])}개", flush=True)

    note = (
        '<div class="note">'
        f'질문 {len(questions)}개 · 모델 claude-haiku-5-5 · 점수 하한 -3 미만 청크 제외 · '
        f'quote 검사: 통과 {summary["ok"]}, 실패 {summary["fail"]}, 보류 {summary["held"]}개 질문. '
        "쪽과 조항은 모델이 아니라 청크 메타데이터에서 채웠다."
        "</div>"
    )
    page = (
        '<!doctype html><html lang="ko"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>약관 답변 검토</title><style>{CSS}</style></head><body>"
        "<h1>약관 근거 답변 검토</h1>"
        f"{note}{''.join(sections)}</body></html>"
    )
    OUT.write_text(page, encoding="utf-8")
    print(f"저장: {OUT}")


if __name__ == "__main__":
    main()
