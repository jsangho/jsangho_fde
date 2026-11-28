"""답변기(answer.py) 평가: 검색 Recall@5·MRR, LLM-as-a-Judge 근거 충실도(0·1·2), 보류 정확도.

- 정답 쪽: eval_set.json의 gold_pages (policy.pdf에서 직접 확인).
- 검색: retrieve(query, 5)의 쪽 번호로 Recall@5와 MRR 계산 (정답이 있는 질문만).
- 답변: answer(question) 결과. 보류가 아니면 채점 LLM이 답변을 검색 청크 근거와 대조해 0·1·2점.
  0: 근거와 어긋남 · 1: 일부만 근거 있음 · 2: 모두 근거로 뒷받침.
- in_policy=false 질문은 보류해야 맞다. 답하면 실패.
- 채점 LLM: claude-haiku-5-5 (CLAUDE.md). 키는 answer.py와 같은 방식으로 읽는다.

결과: eval_results.json, eval_report.html.
실행: venv/bin/python experiments/week2/RAG/search/eval_answer.py [--label 이름]
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

from answer import MODEL, _get_client, answer
from search import retrieve

HERE = Path(__file__).resolve().parent
EVAL_SET = HERE / "eval_set.json"
RESULTS = HERE / "eval_results.json"
REPORT = HERE / "eval_report.html"
TOP_K = 5

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "score": {"type": "integer", "enum": [0, 1, 2]},
        "reason": {"type": "string"},
    },
    "required": ["score", "reason"],
    "additionalProperties": False,
}

JUDGE_SYSTEM = """너는 답변의 근거 충실도를 채점하는 심사자다. 질문과 답변, 그리고 근거(약관 발췌)만 보고 판단한다.
채점 기준:
- 2: 답변의 모든 주장이 근거 발췌로 뒷받침된다.
- 1: 답변의 일부 주장만 근거로 뒷받침되고, 나머지는 근거가 없다.
- 0: 답변이 근거와 어긋나거나, 근거에 없는 내용을 사실처럼 말한다.
근거에 없는 내용을 답에서 빼는 것은 감점이 아니다. 답이 근거를 정확히 반영했는지만 본다."""


def _judge(question: str, answer_text: str, chunks: list[dict]) -> dict:
    evidence = "\n\n".join(
        f"[{i}] p.{c['page']} {c.get('clause') or ''}\n{c['text']}" for i, c in enumerate(chunks, start=1)
    )
    user = (
        f"<근거 발췌>\n{evidence}\n</근거 발췌>\n\n"
        f"질문: {question}\n\n<답변>\n{answer_text}\n</답변>\n\n"
        "답변의 근거 충실도를 score(0·1·2)와 reason(한두 문장, 한글)으로 답하라."
    )
    msg = _get_client().messages.create(
        model=MODEL,
        max_tokens=1500,
        system=JUDGE_SYSTEM,
        output_config={"format": {"type": "json_schema", "schema": JUDGE_SCHEMA}},
        messages=[{"role": "user", "content": user}],
    )
    if msg.stop_reason != "end_turn":
        raise RuntimeError(f"심사 응답이 정상 종료되지 않음: {msg.stop_reason}")
    text = next(b.text for b in msg.content if b.type == "text")
    return json.loads(text)


def _rank_of_gold(pages: list[int], gold: list[int]) -> int | None:
    for i, p in enumerate(pages, start=1):
        if p in gold:
            return i
    return None


def evaluate(label: str, eval_set: Path) -> dict:
    items = json.loads(eval_set.read_text(encoding="utf-8"))
    rows = []
    for it in items:
        q = it["question"]
        row = {"id": it["id"], "question": q, "in_policy": it["in_policy"],
               "gold_pages": it["gold_pages"], "evidence": it.get("evidence", "")}

        # 1) 검색: retrieve(query, 5)의 쪽 번호
        found = retrieve(q, TOP_K)
        pages = [r["page"] for r in found]
        row["retrieved_pages"] = pages
        row["rank"] = _rank_of_gold(pages, it["gold_pages"]) if it["gold_pages"] else None

        # 2) 답변. 응답 오류(예: max_tokens)는 그 문항만 오류로 기록하고 평가는 계속한다.
        try:
            a = answer(q)
        except RuntimeError as e:
            row.update({"answer": "", "held": False, "citations": [], "dropped": 0,
                        "judge": None, "error": str(e)})
            rows.append(row)
            print(it["id"], "오류", str(e), flush=True)
            continue
        row["answer"] = a["answer"]
        row["held"] = a["held"]
        row["citations"] = a["citations"]
        row["dropped"] = a["dropped"]
        row["error"] = ""

        # 3) 채점: 보류가 아니면 근거 충실도 0·1·2, 보류면 보류 판정
        row["judge"] = None
        if not a["held"]:
            try:
                row["judge"] = _judge(q, a["answer"], a["retrieved"])
            except RuntimeError as e:
                row["error"] = f"채점 오류: {e}"
        rows.append(row)
        print(it["id"], "보류" if a["held"] else f"점수 {row['judge']['score']}",
              f"rank {row['rank']}" if it["in_policy"] else "", flush=True)

    inp = [r for r in rows if r["in_policy"]]
    outp = [r for r in rows if not r["in_policy"]]
    recall = sum(1 for r in inp if r["rank"] is not None) / len(inp)
    mrr = sum((1 / r["rank"]) if r["rank"] else 0.0 for r in inp) / len(inp)
    answered = [r for r in rows if r["judge"] is not None]
    faith = sum(r["judge"]["score"] for r in answered) / len(answered) if answered else 0.0
    summary = {
        "label": label,
        "recall_at_5": round(recall, 3),
        "mrr": round(mrr, 3),
        "faithfulness_mean": round(faith, 3),
        "faithfulness_hist": {s: sum(1 for r in answered if r["judge"]["score"] == s) for s in (0, 1, 2)},
        "in_policy_held": sum(1 for r in inp if r["held"]),
        "errors": sum(1 for r in rows if r.get("error")),
        "out_policy_held_ok": sum(1 for r in outp if r["held"]),
        "out_policy_total": len(outp),
    }
    return {"summary": summary, "rows": rows}


def _badge(r: dict) -> str:
    if r.get("error"):
        cls, txt = "bad", "오류"
    elif r["held"]:
        cls, txt = "hold", "보류"
    elif r["judge"]["score"] == 2:
        cls, txt = "good", "2점"
    elif r["judge"]["score"] == 1:
        cls, txt = "mid", "1점"
    else:
        cls, txt = "bad", "0점"
    return f'<span class="badge {cls}">{txt}</span>'


def render(result: dict) -> str:
    s = result["summary"]
    rows_html = []
    for r in result["rows"]:
        if r["in_policy"]:
            rk = f"{r['rank']}위" if r["rank"] else "없음"
            search_cell = f"정답 쪽 {r['gold_pages']} · 검색 Top-5 쪽 {r['retrieved_pages']} · 첫 정답 순위 {rk}"
        else:
            search_cell = f"정답 없음 · 검색 Top-5 쪽 {r['retrieved_pages']}"
        if r["citations"]:
            cites = "".join(
                f"<li>[{c['n']}] p.{c['page']} {html.escape(c['clause'] or '-')} · "
                f"<span class=\"{'ok' if c['quote_ok'] else 'fail'}\">quote {'통과' if c['quote_ok'] else '실패'}</span>"
                f"<div class=\"quote\">{html.escape(c['quote'])}</div></li>"
                for c in r["citations"]
            )
            cite_html = f"<ul class=\"cites\">{cites}</ul>"
        else:
            cite_html = "<div class=\"note\">인용 없음</div>"
        if r.get("error"):
            judge_html = f"{_badge(r)}<div class=\"reason fail\">{html.escape(r['error'])}</div>"
        elif r["judge"] is not None:
            judge_html = f"{_badge(r)}<div class=\"reason\">{html.escape(r['judge']['reason'])}</div>"
        else:
            judge_html = _badge(r)
        if not r["in_policy"]:
            judge_html += ('<div class="reason">보류가 맞음</div>' if r["held"]
                           else '<div class="reason fail">답하면 안 되는 질문에 답함</div>')
        rows_html.append(
            "<tr>"
            f"<td>{html.escape(r['id'])}<div class=\"note\">{'정책 내' if r['in_policy'] else '정책 외'}</div></td>"
            f"<td>{html.escape(r['question'])}</td>"
            f"<td class=\"ans\">{html.escape(r['answer'])}</td>"
            f"<td>{cite_html}</td>"
            f"<td>{judge_html}</td>"
            f"<td class=\"note\">{html.escape(search_cell)}</td>"
            "</tr>"
        )

    hist = {int(k): v for k, v in s["faithfulness_hist"].items()}
    summary_html = (
        '<table class="sum"><tr><th>지표</th><th>값</th><th>설명</th></tr>'
        f"<tr><td>Recall@5</td><td>{s['recall_at_5']:.3f}</td><td>정답 쪽이 Top-5에 든 질문 비율 (정답이 있는 질문만)</td></tr>"
        f"<tr><td>MRR</td><td>{s['mrr']:.3f}</td><td>첫 정답 쪽 순위의 역수 평균 (없으면 0)</td></tr>"
        f"<tr><td>근거 충실도 평균</td><td>{s['faithfulness_mean']:.2f}</td>"
        f"<td>보류하지 않은 답변의 0·1·2점 평균. 2점 {hist[2]}개, 1점 {hist[1]}개, 0점 {hist[0]}개</td></tr>"
        f"<tr><td>정책 내인데 보류</td><td>{s['in_policy_held']}</td><td>답할 수 있는 질문을 보류한 수</td></tr>"
        f"<tr><td>정책 외 보류 정확도</td><td>{s['out_policy_held_ok']} / {s['out_policy_total']}</td>"
        "<td>정책 외 질문을 제대로 보류한 수</td></tr>"
        "</table>"
    )
    css = """
body { font-family: -apple-system, "Noto Sans KR", sans-serif; margin: 24px; color: #111; background: #fafafa; }
h1 { font-size: 20px; } h2 { font-size: 16px; }
.note { font-size: 12px; color: #555; }
table { border-collapse: collapse; background: #fff; font-size: 13px; margin-bottom: 18px; }
table.sum td, table.sum th { border: 1px solid #ddd; padding: 6px 10px; }
table.main { width: 100%; }
table.main td, table.main th { border: 1px solid #ddd; padding: 6px 8px; vertical-align: top; text-align: left; }
th { background: #f3f4f6; }
.ans { white-space: pre-wrap; line-height: 1.55; min-width: 260px; }
.quote { font-size: 12px; color: #333; white-space: pre-wrap; margin-top: 2px; }
ul.cites { margin: 0; padding-left: 16px; }
.reason { font-size: 12px; color: #374151; margin-top: 4px; }
.ok { color: #15803d; font-weight: 600; } .fail { color: #dc2626; font-weight: 600; }
.badge { font-size: 12px; padding: 2px 8px; border-radius: 4px; font-weight: 600; }
.badge.good { background: #dcfce7; color: #166534; } .badge.mid { background: #fef9c3; color: #854d0e; }
.badge.bad { background: #fee2e2; color: #991b1b; } .badge.hold { background: #e5e7eb; color: #374151; }
"""
    return (
        '<!doctype html><html lang="ko"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>답변기 평가 {html.escape(s['label'])}</title><style>{css}</style></head><body>"
        f"<h1>답변기 평가 · {html.escape(s['label'])}</h1>"
        '<div class="note">모델 claude-haiku-5-5 · 검색 retrieve(query, 5) · 점수 하한 -3 · '
        "채점은 답변과 검색 청크를 대조한 LLM 판정(답변기와 같은 모델이라 자기 채점 편향 가능)입니다.</div>"
        f"{summary_html}"
        "<h2>질문별 결과</h2>"
        '<table class="main"><tr><th>id</th><th>질문</th><th>답변</th><th>인용 쪽/조항 · quote 검사</th>'
        "<th>근거 충실도 · 보류</th><th>검색</th></tr>"
        f"{''.join(rows_html)}</table></body></html>"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="baseline")
    ap.add_argument("--set", default=str(EVAL_SET), help="평가 세트 JSON 경로")
    ap.add_argument("--results", default=str(RESULTS), help="결과 JSON 저장 경로")
    ap.add_argument("--report", default=str(REPORT), help="HTML 리포트 저장 경로")
    args = ap.parse_args()
    result = evaluate(args.label, Path(args.set))
    Path(args.results).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    Path(args.report).write_text(render(result), encoding="utf-8")
    print(json.dumps(result["summary"], ensure_ascii=False, indent=2))
    print(f"저장: {args.report}")


if __name__ == "__main__":
    main()
