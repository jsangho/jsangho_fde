"""1~3단계: p038.md를 3가지 방식으로 청킹하고 chunk_compare.html로 비교.

- 고정 길이: 200자, 40자 겹침
- 재귀 분할: RecursiveCharacterTextSplitter, 200자, 40자 겹침
- 문서 구조: 줄 맨 앞 '제n조'에서 자르기
- 메타데이터(규칙 기반, LLM 없음): page, section(PDF 목차의 관), clause(조항 번호·제목), 글자 수
실행: venv/bin/python experiments/week2/RAG/chunking/chunk_compare.py
"""

from __future__ import annotations

import base64
import html
from pathlib import Path
from statistics import mean

import pymupdf

import chunk_lib as L

HERE = Path(__file__).resolve().parent
OUT_HTML = HERE / "chunk_compare.html"
TARGET_PAGE = 38

METHODS = [
    ("고정 길이 200자·40자 겹침", L.fixed_chunks),
    ("재귀 분할 200자·40자 겹침", L.recursive_chunks),
    ("문서 구조(제n조)", L.structure_chunks),
]


def page_image_b64(page_no: int) -> str:
    doc = pymupdf.open(L.PDF_PATH)
    pix = doc[page_no - 1].get_pixmap(dpi=110)
    doc.close()
    return base64.b64encode(pix.tobytes("png")).decode("ascii")


def build_method(text: str, offsets, splitter) -> list[dict]:
    rows = []
    for i, ch in enumerate(splitter(text), start=1):
        meta = L.metadata_for(text, ch, offsets)
        rows.append({"no": i, "text": ch.text, **meta})
    return rows


def summary(rows: list[dict]) -> dict:
    lens = [r["chars"] for r in rows] or [0]
    return {
        "count": len(rows),
        "avg": round(mean(lens), 1),
        "min": min(lens),
        "max": max(lens),
        "no_clause": sum(1 for r in rows if not r["clause"]),
    }


def render_column(name: str, rows: list[dict]) -> str:
    cards = []
    for r in rows:
        clause = html.escape(r["clause"]) if r["clause"] else '<span class="empty">(알 수 없음)</span>'
        cards.append(
            f'<div class="card">'
            f'<div class="meta"><b>#{r["no"]}</b> · p{r["page"]} · '
            f'<span>{html.escape(r["section"]) or "-"}</span> · '
            f'<span>{clause}</span> · {r["chars"]}자</div>'
            f'<pre>{html.escape(r["text"])}</pre></div>'
        )
    return (
        f'<section class="panel col"><h2>{html.escape(name)}'
        f' <span class="count">{len(rows)}개</span></h2>'
        + "".join(cards)
        + "</section>"
    )


def build_html(img_b64: str, columns: list[tuple[str, list[dict]]]) -> str:
    stats = [(name, summary(rows)) for name, rows in columns]
    table_rows = "".join(
        f"<tr><td>{html.escape(n)}</td><td>{s['count']}</td><td>{s['avg']}</td>"
        f"<td>{s['min']}</td><td>{s['max']}</td><td>{s['no_clause']}</td></tr>"
        for n, s in stats
    )
    cols_html = "".join(render_column(n, rows) for n, rows in columns)
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>청킹 방식 비교 · policy.pdf {TARGET_PAGE}쪽</title>
<style>
  :root {{ --bg:#f6f7f9; --fg:#1d232b; --muted:#6b7480; --line:#dde1e7; --accent:#0f766e; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:"Noto Sans KR", system-ui, sans-serif; background:var(--bg); color:var(--fg); }}
  header {{ padding:16px 20px; background:#fff; border-bottom:1px solid var(--line); }}
  header h1 {{ margin:0 0 4px; font-size:18px; }}
  header p {{ margin:0; color:var(--muted); font-size:13px; }}
  .summary {{ padding:14px 20px 0; }}
  table {{ border-collapse:collapse; background:#fff; font-size:13px; min-width:520px; }}
  th, td {{ border:1px solid var(--line); padding:6px 10px; text-align:right; }}
  th:first-child, td:first-child {{ text-align:left; }}
  th {{ background:#fafbfc; }}
  .wrap {{ display:grid; grid-template-columns: minmax(260px, 1fr) repeat(3, minmax(0, 1.25fr)); gap:14px; padding:14px 20px 24px; align-items:start; }}
  .panel {{ background:#fff; border:1px solid var(--line); border-radius:8px; overflow:hidden; }}
  .panel h2 {{ margin:0; padding:10px 12px; font-size:14px; border-bottom:1px solid var(--line); background:#fafbfc; }}
  .count {{ color:var(--muted); font-weight:400; font-size:12px; }}
  .orig img {{ width:100%; display:block; }}
  .orig .cap {{ padding:8px 12px; font-size:12px; color:var(--muted); }}
  .card {{ border-bottom:1px solid var(--line); padding:8px 10px; }}
  .card .meta {{ font-size:12px; color:var(--muted); margin-bottom:4px; line-height:1.5; }}
  .card .meta b {{ color:var(--fg); }}
  .card .empty {{ color:#b91c1c; }}
  .card pre {{ margin:0; white-space:pre-wrap; word-break:break-word; font-size:12.5px; line-height:1.55;
              font-family:"Noto Sans KR", system-ui, sans-serif; }}
  @media (max-width: 1200px) {{ .wrap {{ grid-template-columns:1fr; }} }}
</style></head>
<body>
<header>
  <h1>청킹 방식 비교 · policy.pdf {TARGET_PAGE}쪽</h1>
  <p>입력: md/p038.md (Docling 파싱 결과). 메타데이터는 LLM 없이 규칙(정규식, PDF 목차)으로 만들었다.</p>
</header>
<div class="summary">
  <table>
    <tr><th>방식</th><th>청크 수</th><th>평균 글자 수</th><th>최소</th><th>최대</th><th>조항 알 수 없음</th></tr>
    {table_rows}
  </table>
</div>
<div class="wrap">
  <section class="panel orig">
    <h2>원문 {TARGET_PAGE}쪽</h2>
    <img alt="원문 {TARGET_PAGE}쪽" src="data:image/png;base64,{img_b64}">
    <div class="cap">section: {html.escape(L.section_for_page(TARGET_PAGE))}</div>
  </section>
  {cols_html}
</div>
</body></html>
"""


def main() -> None:
    text, offsets = L.load_pages(range(TARGET_PAGE, TARGET_PAGE + 1))
    columns = []
    for name, splitter in METHODS:
        rows = build_method(text, offsets, splitter)
        columns.append((name, rows))
        s = summary(rows)
        print(f"{name}: 청크 {s['count']}개, 평균 {s['avg']}자, 최소 {s['min']}, 최대 {s['max']}, 조항 없음 {s['no_clause']}")
    OUT_HTML.write_text(build_html(page_image_b64(TARGET_PAGE), columns), encoding="utf-8")
    print(f"저장: {OUT_HTML}")


if __name__ == "__main__":
    main()
