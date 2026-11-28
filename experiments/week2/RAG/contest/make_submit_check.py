"""질문별 Top-5(순위, 쪽 번호, 점수, 원문)를 submit_check.html로 저장한다.

입력: retrieval.json (baseline.py가 만든 질문별 Top-5). 제출 파일과 같은 내용이다.
실행: venv/bin/python experiments/week2/RAG/contest/make_submit_check.py
"""
import html
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows = json.loads((HERE / "retrieval.json").read_text(encoding="utf-8"))
sub = json.loads((HERE / "submission.json").read_text(encoding="utf-8"))["results"]
size = (HERE / "submission.json").stat().st_size

top1_pages = Counter(r["top"][0]["page"] for r in rows)
all_pages = Counter(t["page"] for r in rows for t in r["top"])
CSS = """
body { font-family: -apple-system, "Noto Sans KR", sans-serif; margin: 24px; color: #111; background: #fafafa; }
h1 { font-size: 20px; } h2 { font-size: 15px; margin: 0 0 8px; }
.note { font-size: 12px; color: #555; line-height: 1.6; margin-bottom: 14px; }
.card { background: #fff; border: 1px solid #ddd; border-radius: 8px; padding: 12px 14px; margin-bottom: 14px; }
.p { border: 1px solid #ccc; border-radius: 6px; padding: 8px 10px; margin: 6px 0; font-size: 13px; line-height: 1.5; }
.p.r1 { border-color: #16a34a; }
.meta { font-size: 12px; color: #555; margin-bottom: 4px; }
.txt { white-space: pre-wrap; }
table { border-collapse: collapse; font-size: 13px; margin-bottom: 14px; background: #fff; }
td, th { border: 1px solid #ddd; padding: 4px 8px; text-align: left; }
"""


def pages_table(counter: Counter) -> str:
    body = "".join(f"<tr><td>{p}쪽</td><td>{n}</td></tr>" for p, n in counter.most_common(15))
    return f"<table><tr><th>쪽</th><th>등장 횟수</th></tr>{body}</table>"


sections = []
for r, s in zip(rows, sub):
    assert r["id"] == s["id"] and s["contexts"] == [t["text"] for t in r["top"]]
    items = []
    for t in r["top"]:
        cls = "p r1" if t["rank"] == 1 else "p"
        items.append(
            f'<div class="{cls}"><div class="meta">{t["rank"]}위 · p.{t["page"]} · {html.escape(t["chunk_id"])} '
            f'· 코사인 {t["score"]:.4f} · {len(t["text"])}자</div>'
            f'<div class="txt">{html.escape(t["text"])}</div></div>'
        )
    pages = " / ".join(f"p.{t['page']}" for t in r["top"])
    sections.append(
        f'<section class="card"><h2>{html.escape(r["id"])}. {html.escape(r["question"])}</h2>'
        f'<div class="note">Top-5 쪽: {pages}</div>{"".join(items)}</section>'
    )

page = (
    '<!doctype html><html lang="ko"><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width,initial-scale=1">'
    f"<title>제출 점검 Baseline</title><style>{CSS}</style></head><body>"
    "<h1>제출 점검 · Baseline (Vector Top-5)</h1>"
    f'<div class="note">질문 {len(rows)}개 · 제출 파일 {size:,}바이트 · '
    "파싱 pymupdf4llm(OCR 끔) · 청킹 500자/100자 겹침 · multilingual-e5-small · Chroma 코사인 · "
    "passage는 제출 파일의 contexts와 같은 원문이다. 초록 테두리는 1위.</div>"
    "<h2>Top-1 쪽 분포(상위 15)</h2>" + pages_table(top1_pages) +
    "<h2>Top-5 전체 쪽 분포(상위 15)</h2>" + pages_table(all_pages) +
    "".join(sections) + "</body></html>"
)
(HERE / "submit_check.html").write_text(page, encoding="utf-8")
print("저장:", HERE / "submit_check.html", f"({len(page):,}자)")
