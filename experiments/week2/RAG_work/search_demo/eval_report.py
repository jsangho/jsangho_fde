"""답변기 평가: 검색(쪽·청크 정답) + 답변 근거 충실도(Haiku 채점) + 보류 확인 → eval_report.html

단계
0. eval_set.json 만들기
   - eval_questions.json(30) + eval_hard.json(30): 이미 정답 청크가 있다 → 청크의 쪽 번호를 정답 쪽으로 쓴다.
   - test_questions.json(10): 약관 내 8개는 정답 청크를 직접 달았고(쪽 번호는 청크에서), 약관 외 2개는 정답 없음.
1. 검색: retrieve(질문, 5)의 쪽 번호로 Recall@5(쪽), MRR(쪽). 60개는 청크 단위 Recall@5·MRR도 같이 낸다.
2. 답변: answer_from_pool(질문, retrieve 결과) — answer()와 같은 경로다. 근거 충실도를 Haiku가 0·1·2로 채점한다.
   약관 외 질문은 보류했는지 확인한다.
- 중간 결과는 eval_raw.json에 쌓아서 끊겨도 이어서 돌 수 있다.

실행(프로젝트 venv, ANTHROPIC_API_KEY 필요):
    venv/bin/python experiments/week2/RAG_work/search_demo/eval_report.py
"""

from __future__ import annotations

import html
import json
import re
import statistics
import sys
from pathlib import Path

import anthropic

from answer import MODEL, RERANK_THRESHOLD, TOP_CHUNKS, answer_from_pool, api_key
from search import retrieve

HERE = Path(__file__).resolve().parent
RAG = HERE.parent
CHUNKS = RAG / "chunk_compare" / "chunks.jsonl"
GEN_SETS = [RAG / "model_compare" / "eval_questions.json", RAG / "model_compare" / "eval_hard.json"]
TEST_QS = HERE / "test_questions.json"
EVAL_SET = HERE / "eval_set.json"
RAW = HERE / "eval_raw.json"
OUT = HERE / "eval_report.html"

# 테스트 질문 중 약관 내 8개의 정답 청크(직접 확인한 값)
TEST_GOLD = {
    "t01": ["c0014"], "t02": ["c0016"], "t03": ["c0018"], "t04": ["c0026"],
    "t05": ["c0003", "c0004"], "t06": ["c0010"], "t07": ["c0037"], "t08": ["c0056"],
}


def chunk_pages() -> dict[str, int]:
    return {json.loads(l)["chunk_id"]: json.loads(l)["page"] for l in CHUNKS.open(encoding="utf-8")}


def build_eval_set() -> list[dict]:
    pages = chunk_pages()
    items = []
    for path in GEN_SETS:
        for q in json.loads(path.read_text(encoding="utf-8")):
            items.append({
                "id": f"{path.stem.replace('eval_', '')}:{q['id']}",
                "question": q["question"], "in_policy": True,
                "gold_chunks": q["gold"], "gold_pages": sorted({pages[c] for c in q["gold"]}),
                "source": path.name,
            })
    for q in json.loads(TEST_QS.read_text(encoding="utf-8")):
        gold = TEST_GOLD.get(q["id"], [])
        items.append({
            "id": f"test:{q['id']}", "question": q["question"], "in_policy": q["in_policy"],
            "gold_chunks": gold, "gold_pages": sorted({pages[c] for c in gold}),
            "source": "test_questions.json",
        })
    EVAL_SET.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    return items


def rank_of(ids_or_pages: list, gold: set) -> int | None:
    for i, x in enumerate(ids_or_pages, 1):
        if x in gold:
            return i
    return None


JUDGE_PROMPT = """당신은 답변의 근거 충실도를 채점합니다. 질문, 답변, 답변이 인용한 근거 청크가 주어집니다.
답변의 주장이 근거 청크 본문으로 뒷받침되는지 보고 점수를 매기세요.

0: 근거와 어긋나거나, 근거에 없는 내용을 말함
1: 일부 주장만 근거가 있음
2: 답변의 모든 주장이 근거로 뒷받침됨

출력은 JSON 한 줄만: {{"score": 0 또는 1 또는 2, "reason": "한 문장"}}

[질문]
{q}

[답변]
{a}

[근거 청크]
{ctx}
"""


def judge(client: anthropic.Anthropic, question: str, answer_text: str, cited: list[dict]) -> dict:
    ctx = "\n\n".join(f"[{c['number']}] p.{c['page']} {c['clause']}\n{c['text']}" for c in cited)
    resp = client.messages.create(
        model=MODEL, max_tokens=4000,
        messages=[{"role": "user", "content": JUDGE_PROMPT.format(q=question, a=answer_text, ctx=ctx)}],
    )
    raw = "".join(b.text for b in resp.content if b.type == "text")
    m = re.search(r"\{.*\}", raw, re.S)
    obj = json.loads(m.group(0))
    return {"score": int(obj["score"]), "reason": str(obj.get("reason", ""))}


def evaluate(items: list[dict]) -> list[dict]:
    raw = json.loads(RAW.read_text(encoding="utf-8")) if RAW.exists() else {}
    client = anthropic.Anthropic(api_key=api_key())
    for n, it in enumerate(items, 1):
        if it["id"] in raw:
            continue
        pool = retrieve(it["question"], TOP_CHUNKS)
        res = answer_from_pool(it["question"], pool)
        retrieved_pages = [r["page"] for r in pool]
        gold_pages = set(it["gold_pages"])
        gold_chunks = set(it["gold_chunks"])
        rec = {
            "id": it["id"], "question": it["question"], "in_policy": it["in_policy"],
            "gold_pages": it["gold_pages"], "gold_chunks": it["gold_chunks"],
            "retrieved": [{"chunk_id": r["chunk_id"], "page": r["page"], "clause": r["clause"],
                           "score": round(r["score"], 4)} for r in pool],
            "page_rank": rank_of(retrieved_pages, gold_pages) if gold_pages else None,
            "chunk_rank": rank_of([r["chunk_id"] for r in pool], gold_chunks) if gold_chunks else None,
            "refused": res["refused"], "answer": res["answer"], "citations": res["citations"],
            "quote_ok": res["checks"]["all_quotes_ok"], "markers_ok": res["checks"]["markers_match"],
            "quote_items": res["checks"]["items"],
            "judge": None,
        }
        if it["in_policy"] and not res["refused"]:
            cited = [{**c, "text": pool[c["number"] - 1]["text"]} for c in res["citations"]
                     if 1 <= c["number"] <= len(pool)]
            rec["judge"] = judge(client, it["question"], res["answer"], cited)
        raw[it["id"]] = rec
        RAW.write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"[{n}/{len(items)}] {it['id']} 쪽순위={rec['page_rank']} 보류={rec['refused']} "
              f"judge={rec['judge']['score'] if rec['judge'] else '-'}", flush=True)
    return [raw[it["id"]] for it in items]


def metrics(rows: list[dict]) -> dict:
    gen = [r for r in rows if r["in_policy"]]
    test_in = [r for r in gen if r["id"].startswith("test:")]
    labeled = [r for r in gen if not r["id"].startswith("test:")]
    out = {}
    out["n_in_policy"] = len(gen)
    out["page_recall5"] = statistics.mean(
        len({p for p in r["gold_pages"] if p in {x["page"] for x in r["retrieved"]}}) / len(r["gold_pages"]) for r in gen)
    out["page_mrr"] = statistics.mean((1 / r["page_rank"]) if r["page_rank"] else 0.0 for r in gen)
    out["page_hit1"] = statistics.mean(1.0 if r["page_rank"] == 1 else 0.0 for r in gen)
    out["chunk_recall5"] = statistics.mean(
        1.0 if r["chunk_rank"] else 0.0 for r in labeled)
    out["chunk_mrr"] = statistics.mean((1 / r["chunk_rank"]) if r["chunk_rank"] else 0.0 for r in labeled)
    out["n_labeled"] = len(labeled)
    answered = [r for r in gen if not r["refused"]]
    out["answer_rate"] = len(answered) / len(gen)
    scores = [r["judge"]["score"] for r in answered if r["judge"]]
    out["judge_mean"] = statistics.mean(scores) if scores else 0.0
    out["judge_dist"] = {s: scores.count(s) for s in (0, 1, 2)}
    out["refusal_refused"] = sum(1 for r in rows if not r["in_policy"] and r["refused"])
    out["refusal_total"] = sum(1 for r in rows if not r["in_policy"])
    out["quote_fail"] = sum(1 for r in rows if not r["quote_ok"])
    out["quote_wrong_number"] = sum(
        1 for r in rows if any((not i.get("quote_ok")) and i.get("quote_elsewhere") for i in r.get("quote_items", [])))
    out["marker_fail"] = sum(1 for r in rows if not r["markers_ok"])
    return out


def pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def build_html(rows: list[dict], m: dict) -> None:
    trs = ""
    for r in rows:
        retrieved_pages = " ".join(f"{x['page']}" for x in r["retrieved"])
        rank = r["page_rank"] if r["page_rank"] else "–"
        judge = r["judge"]
        jcell = f"{judge['score']} <span class='muted'>{html.escape(judge['reason'])}</span>" if judge else (
            "보류" if r["refused"] else "–")
        ref = "" if r["in_policy"] else ("<span class='ok'>보류 ✓</span>" if r["refused"] else "<span class='ng'>답함 ✗</span>")
        trs += (f"<tr><td class='l'>{html.escape(r['id'])}<div class='muted'>{html.escape(r['question'])}</div></td>"
                f"<td>{'약관 내' if r['in_policy'] else '약관 외'}</td>"
                f"<td>{' '.join(map(str, r['gold_pages'])) or '–'}</td>"
                f"<td>{retrieved_pages}</td><td>{rank}</td>"
                f"<td class='l'>{jcell}</td><td>{ref}</td>"
                f"<td class='l'><pre>{html.escape(r['answer'])}</pre></td></tr>")
    dist = m["judge_dist"]
    doc = f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>답변기 평가 리포트</title>
<style>
  body {{ margin:0; font-family:"Noto Sans KR", system-ui, sans-serif; background:#f6f7f9; color:#1d232b; }}
  header {{ background:#fff; border-bottom:1px solid #dde1e7; padding:14px 18px; }}
  header h1 {{ font-size:17px; margin:0 0 6px; }}
  header p {{ margin:0; font-size:13px; color:#6b7480; line-height:1.6; }}
  .cards {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap:10px; padding:14px 18px; }}
  .card {{ background:#fff; border:1px solid #dde1e7; border-radius:8px; padding:10px 12px; }}
  .card .k {{ font-size:12px; color:#6b7480; }}
  .card .v {{ font-size:20px; font-weight:700; margin-top:2px; }}
  .card .s {{ font-size:11.5px; color:#6b7480; margin-top:2px; }}
  table {{ border-collapse:collapse; background:#fff; font-size:12.5px; margin:0 18px 18px; width:calc(100% - 36px); }}
  th, td {{ border:1px solid #e5e7eb; padding:5px 7px; text-align:center; vertical-align:top; }}
  td.l {{ text-align:left; }}
  td pre {{ margin:0; white-space:pre-wrap; word-break:break-word; font-family:ui-monospace,"D2Coding",monospace; font-size:11.5px; max-height:120px; overflow:auto; }}
  .muted {{ color:#6b7480; font-size:11.5px; }}
  .ok {{ color:#15803d; font-weight:700; }} .ng {{ color:#b91c1c; font-weight:700; }}
  h2 {{ font-size:14px; margin:0 18px 8px; padding-top:6px; }}
</style></head>
<body>
<header>
  <h1>답변기 평가 리포트</h1>
  <p>약관 내 {m['n_in_policy']}개(정답 청크 달린 질문 {m['n_labeled']}개 + 테스트 질문 {m['n_in_policy'] - m['n_labeled']}개) · 약관 외 {m['refusal_total']}개.
  검색: retrieve(질문, 5), 쪽 단위 정답. 청크 단위 지표는 정답 청크가 있는 {m['n_labeled']}개만.
  답변: answer_from_pool(answer()와 같은 경로), 근거 충실도는 claude-haiku-5-5가 0·1·2로 채점(0 어긋남, 1 일부 근거, 2 모두 근거).</p>
</header>
<div class="cards">
  <div class="card"><div class="k">Recall@5 (쪽)</div><div class="v">{pct(m['page_recall5'])}</div><div class="s">정답 쪽이 상위 5개 안에 든 비율</div></div>
  <div class="card"><div class="k">MRR (쪽)</div><div class="v">{m['page_mrr']:.3f}</div><div class="s">정답 쪽 순위의 역수 평균</div></div>
  <div class="card"><div class="k">Hit@1 (쪽)</div><div class="v">{pct(m['page_hit1'])}</div><div class="s">1위 청크가 정답 쪽</div></div>
  <div class="card"><div class="k">Recall@5 (청크)</div><div class="v">{pct(m['chunk_recall5'])}</div><div class="s">정답 청크 {m['n_labeled']}개 기준</div></div>
  <div class="card"><div class="k">MRR (청크)</div><div class="v">{m['chunk_mrr']:.3f}</div><div class="s">정답 청크 {m['n_labeled']}개 기준</div></div>
  <div class="card"><div class="k">답변률</div><div class="v">{pct(m['answer_rate'])}</div><div class="s">약관 내 질문 중 보류하지 않은 비율</div></div>
  <div class="card"><div class="k">근거 충실도 평균</div><div class="v">{m['judge_mean']:.2f} / 2</div><div class="s">0점 {dist[0]} · 1점 {dist[1]} · 2점 {dist[2]}</div></div>
  <div class="card"><div class="k">약관 외 보류</div><div class="v">{m['refusal_refused']} / {m['refusal_total']}</div><div class="s">보류한 약관 외 질문 수</div></div>
  <div class="card"><div class="k">quote 검사 실패</div><div class="v">{m['quote_fail']}</div><div class="s">quote가 인용한 청크에 없는 질문 수 (그중 다른 검색 청크에는 있음: {m['quote_wrong_number']})</div></div>
</div>
<h2>질문별 결과</h2>
<table>
  <tr><th>질문</th><th>구분</th><th>정답 쪽</th><th>검색 쪽(1~5위)</th><th>정답 쪽 순위</th><th>근거 충실도</th><th>보류 확인</th><th>답변</th></tr>
  {trs}
</table>
</body></html>"""
    OUT.write_text(doc, encoding="utf-8")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    items = build_eval_set()
    print(f"eval_set.json: {len(items)}개 → 평가 시작", flush=True)
    rows = evaluate(items)
    m = metrics(rows)
    build_html(rows, m)
    print(json.dumps(m, ensure_ascii=False, indent=1))
    print(f"저장: {OUT}")


if __name__ == "__main__":
    main()
