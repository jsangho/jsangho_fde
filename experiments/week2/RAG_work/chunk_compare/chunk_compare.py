"""1~4단계: 청킹 방식 비교 (LLM 없음, 규칙만 사용).

- 1·2·3단계: md/p038.md 를 세 방식으로 청킹하고 메타데이터(page, section, clause, 글자 수)를 붙여
  chunk_compare.html 하나로 저장한다.
  방식: 고정 길이(200자, 40자 겹침) / RecursiveCharacterTextSplitter(200자, 40자 겹침) / 문서 구조(줄 맨 앞 '제n조').
- 4단계: 36~45쪽 전체를 조(제n조) 단위로 자른 뒤, 조 안에서 고정 길이(200자, 40자 겹침)로 나눠 chunks.jsonl 저장.

규칙
- section: PDF 목차(outline)의 '제n관' 항목 중, 청크 시작 쪽 이하에서 마지막 것.
- clause: 청크 시작 위치 이전에 나온 마지막 '제n조' 줄(정규식). 앞에 없으면 빈 문자열.
- page: 청크가 시작하는 쪽(1-based).

실행(프로젝트 venv):
    venv/bin/python experiments/week2/RAG_work/chunk_compare/chunk_compare.py
"""

from __future__ import annotations

import base64
import bisect
import html
import json
import re
import statistics
import sys
from pathlib import Path

import pymupdf
from langchain_text_splitters import RecursiveCharacterTextSplitter

HERE = Path(__file__).resolve().parent
PDF = HERE.parent / "pdf_parser_compare" / "data" / "policy.pdf"
MD_DIR = HERE / "md"
OUT_HTML = HERE / "chunk_compare.html"
OUT_JSONL = HERE / "chunks.jsonl"

SIZE = 200
OVERLAP = 40
COMPARE_PAGE = 38
RANGE = range(36, 46)  # 1-based, 36~45쪽
IMG_DPI = 110

# 줄 맨 앞(마크다운 '#', '*', 공백은 허용)의 '제n조' 또는 '제n조의m'
HEADING_RE = re.compile(r'^[ \t#*]*(제\s*\d+\s*조(?:\s*의\s*\d+)?)(?=[\s(\[「"“.·]|$)', re.M)
SECTION_RE = re.compile(r"^제\s*\d+\s*관")


# ---- 공통 규칙 ------------------------------------------------------------

def clause_label(m: re.Match, text: str) -> str:
    """'제n조' 줄에서 조항 번호와 제목을 뽑는다. 예: '제3조 보험금의 지급사유'."""
    num = re.sub(r"\s+", "", m.group(1))
    end = text.find("\n", m.end())
    rest = text[m.end(): len(text) if end < 0 else end].strip().strip("*").strip()
    if rest.startswith("("):
        close = rest.find(")")
        title = rest[1:close] if close > 0 else rest[1:]
    else:
        title = rest
    return f"{num} {title.replace('*', '').strip()}".strip()


def headings(text: str) -> list[tuple[int, str]]:
    return [(m.start(), clause_label(m, text)) for m in HEADING_RE.finditer(text)]


def clause_at(heads: list[tuple[int, str]], pos: int) -> str:
    starts = [h[0] for h in heads]
    i = bisect.bisect_right(starts, pos) - 1
    return heads[i][1] if i >= 0 else ""


def toc_sections() -> list[tuple[int, str]]:
    doc = pymupdf.open(PDF)
    toc = doc.get_toc()
    doc.close()
    return [(pg, title.strip()) for lvl, title, pg in toc if lvl == 2 and SECTION_RE.match(title.strip())]


def section_for(page: int, secs: list[tuple[int, str]]) -> str:
    name = ""
    for pg, title in secs:
        if pg <= page:
            name = title
    return name


def fixed_spans(start: int, end: int) -> list[tuple[int, int]]:
    """[start, end) 안을 SIZE자씩, OVERLAP자 겹쳐 자른다. 마지막 조각이 앞 조각에 완전히 포함되지 않게 멈춘다."""
    spans, i, step = [], start, SIZE - OVERLAP
    while True:
        j = min(i + SIZE, end)
        spans.append((i, j))
        if j >= end:
            break
        i += step
    return spans


def recursive_spans(text: str) -> list[tuple[int, int]]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=SIZE, chunk_overlap=OVERLAP, add_start_index=True)
    docs = splitter.create_documents([text])
    return [(d.metadata["start_index"], d.metadata["start_index"] + len(d.page_content)) for d in docs]


def structural_spans(text: str) -> list[tuple[int, int]]:
    """줄 맨 앞 '제n조'에서 자른다. 첫 조 앞의 글은 따로 한 청크가 된다(clause 빈 값)."""
    bounds = sorted(set([0, len(text)] + [p for p, _ in headings(text)]))
    return [(a, b) for a, b in zip(bounds, bounds[1:]) if text[a:b].strip()]


# ---- 1~3단계: p038 세 방식 비교 --------------------------------------------

def page_chunks(method: str, spans: list[tuple[int, int]], text: str, secs) -> list[dict]:
    heads = headings(text)
    out = []
    for s, e in spans:
        t = text[s:e]
        if not t.strip():
            continue
        out.append({
            "method": method, "text": t, "start": s, "end": e,
            "page": COMPARE_PAGE,
            "section": section_for(COMPARE_PAGE, secs),
            "clause": clause_at(heads, s),
        })
    return out


def stats_of(chunks: list[dict]) -> dict:
    lens = [len(c["text"]) for c in chunks]
    return {
        "count": len(lens),
        "avg": round(statistics.mean(lens), 1) if lens else 0,
        "min": min(lens) if lens else 0,
        "max": max(lens) if lens else 0,
    }


def render_page_image(page_no: int) -> str:
    doc = pymupdf.open(PDF)
    pix = doc[page_no - 1].get_pixmap(dpi=IMG_DPI)
    doc.close()
    return base64.b64encode(pix.tobytes("png")).decode("ascii")


METHOD_LABELS = {
    "fixed": f"고정 길이 {SIZE}자 / 겹침 {OVERLAP}자",
    "recursive": f"재귀 분할 RecursiveCharacterTextSplitter {SIZE}자 / 겹침 {OVERLAP}자",
    "structure": "문서 구조: 줄 맨 앞 '제n조'에서 자르기",
}


def card(i: int, c: dict) -> str:
    meta = (f"<b>#{i}</b> · p.{c['page']} · 관: {html.escape(c['section']) or '-'}<br>"
            f"조: {html.escape(c['clause']) or '(없음)'}<br>"
            f"{len(c['text'])}자 · 위치 {c['start']}–{c['end']}")
    return f'<div class="chunk"><div class="meta">{meta}</div><pre>{html.escape(c["text"])}</pre></div>'


def write_compare_html(methods: dict[str, list[dict]], md_text: str) -> None:
    img = render_page_image(COMPARE_PAGE)
    rows = ""
    for key, chunks in methods.items():
        s = stats_of(chunks)
        rows += (f"<tr><td>{html.escape(METHOD_LABELS[key])}</td><td>{s['count']}</td>"
                 f"<td>{s['avg']}</td><td>{s['min']}</td><td>{s['max']}</td></tr>")
    cols = ""
    for key, chunks in methods.items():
        body = "".join(card(i, c) for i, c in enumerate(chunks, 1))
        cols += f'<section class="panel"><h2>{html.escape(METHOD_LABELS[key])}</h2>{body}</section>'
    doc = f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>청킹 방식 비교 · policy.pdf {COMPARE_PAGE}쪽</title>
<style>
  body {{ margin:0; font-family:"Noto Sans KR", system-ui, sans-serif; background:#f6f7f9; color:#1d232b; }}
  header {{ background:#fff; border-bottom:1px solid #dde1e7; padding:14px 18px; }}
  header h1 {{ font-size:17px; margin:0 0 6px; }}
  header p {{ margin:0; color:#6b7480; font-size:13px; }}
  table {{ border-collapse:collapse; background:#fff; margin:14px 18px; font-size:13px; }}
  th, td {{ border:1px solid #dde1e7; padding:6px 12px; text-align:center; }}
  th:first-child, td:first-child {{ text-align:left; }}
  .wrap {{ display:grid; grid-template-columns: 300px repeat(3, minmax(0,1fr)); gap:14px; padding:0 18px 18px; align-items:start; }}
  .panel {{ background:#fff; border:1px solid #dde1e7; border-radius:8px; overflow:hidden; }}
  .panel h2 {{ font-size:13px; margin:0; padding:10px 12px; border-bottom:1px solid #dde1e7; background:#fafbfc; }}
  .orig img {{ width:100%; display:block; }}
  .orig pre {{ margin:0; padding:10px; font-size:11.5px; line-height:1.5; white-space:pre-wrap; word-break:break-word;
              font-family:ui-monospace,"D2Coding",monospace; border-top:1px solid #dde1e7; max-height:60vh; overflow:auto; }}
  .chunk {{ border-bottom:1px solid #eef0f3; padding:8px 10px; }}
  .chunk .meta {{ font-size:12px; color:#6b7480; margin-bottom:4px; line-height:1.5; }}
  .chunk pre {{ margin:0; white-space:pre-wrap; word-break:break-word; font-size:12.5px; line-height:1.55;
               font-family:ui-monospace,"D2Coding",monospace; }}
  @media (max-width:1100px) {{ .wrap {{ grid-template-columns:1fr; }} }}
</style></head>
<body>
<header>
  <h1>청킹 방식 비교 · policy.pdf {COMPARE_PAGE}쪽</h1>
  <p>LLM 없이 규칙으로만 청킹했다. 청크마다 page(시작 쪽), 관(PDF 목차), 조(시작 위치 앞의 마지막 '제n조'), 글자 수를 붙였다.</p>
</header>
<table>
  <tr><th>방식</th><th>청크 수</th><th>평균 길이(자)</th><th>최소</th><th>최대</th></tr>
  {rows}
</table>
<div class="wrap">
  <section class="panel orig">
    <h2>원문 {COMPARE_PAGE}쪽 (Docling 변환)</h2>
    <img alt="{COMPARE_PAGE}쪽" src="data:image/png;base64,{img}">
    <pre>{html.escape(md_text)}</pre>
  </section>
  {cols}
</div>
</body></html>"""
    OUT_HTML.write_text(doc, encoding="utf-8")


def run_compare() -> None:
    md_text = (MD_DIR / f"p{COMPARE_PAGE:03d}.md").read_text(encoding="utf-8")
    secs = toc_sections()
    methods = {
        "fixed": page_chunks("fixed", fixed_spans(0, len(md_text)), md_text, secs),
        "recursive": page_chunks("recursive", recursive_spans(md_text), md_text, secs),
        "structure": page_chunks("structure", structural_spans(md_text), md_text, secs),
    }
    write_compare_html(methods, md_text)
    for key, chunks in methods.items():
        print(f"[{key}] {stats_of(chunks)}")
    print(f"저장: {OUT_HTML}")


# ---- 4단계: 36~45쪽 조 단위 + 고정 길이 → chunks.jsonl ---------------------

def build_combined() -> tuple[str, list[int], list[int]]:
    parts, page_starts, pos = [], [], 0
    for p in RANGE:
        t = (MD_DIR / f"p{p:03d}.md").read_text(encoding="utf-8").strip()
        page_starts.append(pos)
        parts.append(t)
        pos += len(t) + 1  # "\n"으로 이어 붙인다
    return "\n".join(parts), page_starts, list(RANGE)


def run_jsonl() -> None:
    text, page_starts, pages = build_combined()
    secs = toc_sections()
    heads = headings(text)
    bounds = sorted(set([0, len(text)] + [p for p, _ in heads]))
    rows, unknown = [], 0
    for a, b in zip(bounds, bounds[1:]):
        if not text[a:b].strip():
            continue
        for s, e in fixed_spans(a, b):
            t = text[s:e]
            if not t.strip():
                continue
            page = pages[bisect.bisect_right(page_starts, s) - 1]
            clause = clause_at(heads, a)  # 조 블록의 머리(제n조)에서 얻은 조항
            if not clause:
                unknown += 1
            rows.append({
                "chunk_id": f"c{len(rows) + 1:04d}",
                "text": t,
                "page": page,
                "section": section_for(page, secs),
                "clause": clause,
            })
    with OUT_JSONL.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"저장: {OUT_JSONL} · 청크 {len(rows)}개 · 조항 미확인 {unknown}개(clause 빈 값)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    run_compare()
    run_jsonl()
