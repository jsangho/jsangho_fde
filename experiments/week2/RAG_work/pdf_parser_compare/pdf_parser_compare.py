"""PDF 파서 3종 비교: pymupdf4llm, Docling, MarkItDown.

- 입력: data/policy.pdf (보험 약관, 256쪽)
- 랜덤 10쪽 선택: seed 고정(SEED). 38쪽과 78쪽은 항상 포함한다.
- 각 쪽을 한 쪽짜리 PDF로 잘라 파서 3종으로 Markdown 변환하고, 변환 시간과 글자 수를 잰다.
- 결과: pdf_parser_compare.html 하나(왼쪽 원본 쪽 이미지, 오른쪽 파서 3열).
- CPU만 쓴다. VLM과 OCR은 끈다(Docling do_ocr=False, pymupdf4llm use_ocr=False, MarkItDown은 OCR 없음).

실행(프로젝트 venv):
    venv/bin/python experiments/week2/RAG/pdf_parser_compare/pdf_parser_compare.py
"""

from __future__ import annotations

import base64
import html
import io
import json
import random
import sys
import time
import traceback
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
PDF_PATH = HERE / "data" / "policy.pdf"
OUT_HTML = HERE / "pdf_parser_compare.html"

SEED = 42
SAMPLE_COUNT = 10
FORCED_PAGES = [38, 78]  # 1-based, 항상 포함
PAGE_IMAGE_DPI = 110

PARSERS = ["pymupdf4llm", "Docling", "MarkItDown"]


def choose_pages(total_pages: int) -> list[int]:
    """seed 고정 랜덤으로 나머지 쪽을 뽑고, 강제 포함 쪽과 합쳐 정렬한다(1-based)."""
    rng = random.Random(SEED)
    pool = [p for p in range(1, total_pages + 1) if p not in FORCED_PAGES]
    picked = rng.sample(pool, SAMPLE_COUNT - len(FORCED_PAGES))
    return sorted(set(FORCED_PAGES + picked))


def single_page_pdf(src: pymupdf.Document, page_no: int) -> bytes:
    """1-based 쪽 하나를 담은 PDF 바이트를 만든다."""
    out = pymupdf.open()
    out.insert_pdf(src, from_page=page_no - 1, to_page=page_no - 1)
    data = out.tobytes()
    out.close()
    return data


def page_png_b64(src: pymupdf.Document, page_no: int) -> str:
    pix = src[page_no - 1].get_pixmap(dpi=PAGE_IMAGE_DPI)
    return base64.b64encode(pix.tobytes("png")).decode("ascii")


# ---- 파서 ----------------------------------------------------------------

def make_pymupdf4llm():
    import pymupdf4llm

    def convert(pdf_bytes: bytes) -> str:
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        try:
            return pymupdf4llm.to_markdown(doc, use_ocr=False, show_progress=False)
        finally:
            doc.close()

    return convert


def make_docling():
    from docling.datamodel.base_models import DocumentStream, InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    opts = PdfPipelineOptions()
    opts.do_ocr = False  # OCR 끔, 기본 레이아웃·표 모델만 사용
    converter = DocumentConverter(
        allowed_formats=[InputFormat.PDF],
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)},
    )

    def convert(pdf_bytes: bytes) -> str:
        stream = DocumentStream(name="page.pdf", stream=io.BytesIO(pdf_bytes))
        result = converter.convert(stream)
        return result.document.export_to_markdown()

    return convert


def make_markitdown():
    from markitdown import MarkItDown

    md = MarkItDown(enable_plugins=False)

    def convert(pdf_bytes: bytes) -> str:
        result = md.convert_stream(io.BytesIO(pdf_bytes), file_extension=".pdf")
        return result.text_content

    return convert


PARSER_FACTORIES = {
    "pymupdf4llm": make_pymupdf4llm,
    "Docling": make_docling,
    "MarkItDown": make_markitdown,
}


# ---- 실행 ----------------------------------------------------------------

def run() -> None:
    if not PDF_PATH.exists():
        sys.exit(f"PDF가 없습니다: {PDF_PATH}")

    src = pymupdf.open(PDF_PATH)
    total = src.page_count
    pages = choose_pages(total)
    print(f"전체 {total}쪽, seed={SEED}, 선택 쪽: {pages}")

    converters = {}
    for name in PARSERS:
        try:
            converters[name] = PARSER_FACTORIES[name]()
            print(f"[{name}] 준비 완료")
        except Exception as e:  # 패키지 문제 등
            converters[name] = None
            print(f"[{name}] 준비 실패: {e}")

    # Docling은 첫 호출 때 모델을 읽는다. 시간 측정에서 빼려고 첫 쪽으로 한 번 미리 돌린다.
    if converters.get("Docling"):
        try:
            converters["Docling"](single_page_pdf(src, pages[0]))
        except Exception:
            pass

    results = []  # [{page, image, parsers: {name: {md, sec, chars, error}}}]
    for page_no in pages:
        pdf_bytes = single_page_pdf(src, page_no)
        entry = {"page": page_no, "image": page_png_b64(src, page_no), "parsers": {}}
        for name in PARSERS:
            conv = converters.get(name)
            if conv is None:
                entry["parsers"][name] = {"md": "", "sec": 0.0, "chars": 0, "error": "준비 실패"}
                continue
            t0 = time.perf_counter()
            try:
                md = conv(pdf_bytes) or ""
                err = None
            except Exception:
                md, err = "", traceback.format_exc(limit=2)
            sec = time.perf_counter() - t0
            entry["parsers"][name] = {"md": md, "sec": round(sec, 3), "chars": len(md), "error": err}
            status = f"오류: {err.strip().splitlines()[-1]}" if err else f"{sec:.2f}s, {len(md)}자"
            print(f"  쪽 {page_no:>3} | {name:<12} | {status}")
        results.append(entry)

    src.close()
    write_html(results, total)
    print(f"저장: {OUT_HTML}")


# ---- HTML ----------------------------------------------------------------

def _json_for_script(obj) -> str:
    # </script> 같은 문자열이 스크립트를 끊지 않도록 '<'를 이스케이프한다.
    return json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c")


def write_html(results: list[dict], total_pages: int) -> None:
    data = {"parsers": PARSERS, "pages": results, "total": total_pages, "seed": SEED}
    page_list = ", ".join(str(r["page"]) for r in results)
    OUT_HTML.write_text(
        HTML_TEMPLATE
        .replace("__DATA__", _json_for_script(data))
        .replace("__PAGE_LIST__", html.escape(page_list))
        .replace("__SEED__", str(SEED))
        .replace("__TOTAL__", str(total_pages)),
        encoding="utf-8",
    )


HTML_TEMPLATE = """<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PDF 파서 비교 - policy.pdf</title>
<style>
  :root { --bg:#f6f7f9; --fg:#1d232b; --muted:#6b7480; --line:#dde1e7; --accent:#2563eb; }
  * { box-sizing: border-box; }
  body { margin:0; font-family: "Noto Sans KR", system-ui, sans-serif; background:var(--bg); color:var(--fg); }
  header { position:sticky; top:0; z-index:2; background:#fff; border-bottom:1px solid var(--line);
           padding:12px 18px; display:flex; flex-wrap:wrap; gap:12px; align-items:center; }
  header h1 { font-size:16px; margin:0 12px 0 0; }
  header .meta { color:var(--muted); font-size:13px; }
  .nav { display:flex; gap:6px; align-items:center; margin-left:auto; }
  .nav button { padding:6px 12px; border:1px solid var(--line); background:#fff; border-radius:6px; cursor:pointer; }
  .nav button:disabled { opacity:.4; cursor:default; }
  .nav input { width:70px; padding:6px; border:1px solid var(--line); border-radius:6px; }
  .nav .go { background:var(--accent); color:#fff; border-color:var(--accent); }
  .chips { display:flex; gap:6px; flex-wrap:wrap; }
  .chips button { font-size:12px; padding:3px 8px; border:1px solid var(--line); background:#fff; border-radius:12px; cursor:pointer; }
  .chips button.on { background:var(--accent); color:#fff; border-color:var(--accent); }
  .wrap { display:grid; grid-template-columns: minmax(280px, 1fr) 3fr; gap:14px; padding:14px 18px; align-items:start; }
  .panel { background:#fff; border:1px solid var(--line); border-radius:8px; overflow:hidden; }
  .panel h2 { font-size:14px; margin:0; padding:10px 12px; border-bottom:1px solid var(--line); background:#fafbfc; }
  .orig img { width:100%; display:block; }
  .cols { display:grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap:14px; }
  .col .stat { font-size:13px; padding:8px 12px; border-bottom:1px solid var(--line); color:var(--muted); display:flex; gap:12px; flex-wrap:wrap; }
  .col .stat b { color:var(--fg); }
  .col .stat .err { color:#b91c1c; }
  pre.md { margin:0; padding:12px; white-space:pre-wrap; word-break:break-word; font-size:12.5px; line-height:1.55;
           max-height: 78vh; overflow:auto; font-family: ui-monospace, "D2Coding", monospace; }
  .foot { padding:0 18px 18px; color:var(--muted); font-size:12px; }
  @media (max-width: 1100px) { .wrap { grid-template-columns: 1fr; } .cols { grid-template-columns: 1fr; } }
</style>
</head>
<body>
<header>
  <h1>PDF 파서 비교 · policy.pdf</h1>
  <div class="meta">전체 __TOTAL__쪽 · 랜덤 10쪽(seed __SEED__) · 선택 쪽: __PAGE_LIST__</div>
  <div class="chips" id="chips"></div>
  <div class="nav">
    <button id="prev">◀ 이전</button>
    <input id="pageInput" type="number" min="1" step="1">
    <button class="go" id="go">이동</button>
    <button id="next">다음 ▶</button>
  </div>
</header>

<div class="wrap">
  <section class="panel orig">
    <h2>원본 PDF 쪽 <span id="origLabel"></span></h2>
    <img id="pageImg" alt="원본 쪽">
  </section>
  <section class="cols" id="cols"></section>
</div>
<div class="foot">변환 시간은 쪽 하나를 파서에 넣고 Markdown을 만들 때까지 걸린 벽시계 시간(CPU). Docling 모델 로딩은 측정에서 뺐다. 글자 수는 Markdown 문자열 길이.</div>

<script id="data" type="application/json">__DATA__</script>
<script>
const DATA = JSON.parse(document.getElementById('data').textContent);
const pages = DATA.pages;
let idx = 0;

const chips = document.getElementById('chips');
const cols = document.getElementById('cols');
const input = document.getElementById('pageInput');

function renderChips() {
  chips.innerHTML = '';
  pages.forEach((p, i) => {
    const b = document.createElement('button');
    b.textContent = p.page;
    b.className = i === idx ? 'on' : '';
    b.onclick = () => show(i);
    chips.appendChild(b);
  });
}

function renderCols(p) {
  cols.innerHTML = '';
  DATA.parsers.forEach(name => {
    const r = p.parsers[name];
    const col = document.createElement('div');
    col.className = 'panel col';
    const h = document.createElement('h2');
    h.textContent = name;
    const stat = document.createElement('div');
    stat.className = 'stat';
    if (r.error) {
      stat.innerHTML = '<span class="err"></span>';
      stat.querySelector('.err').textContent = '오류: ' + r.error.trim().split('\\n').slice(-1)[0];
    } else {
      stat.innerHTML = '<span>변환 시간 <b>' + r.sec.toFixed(2) + ' s</b></span><span>글자 수 <b>' + r.chars.toLocaleString() + '</b></span>';
    }
    const pre = document.createElement('pre');
    pre.className = 'md';
    pre.textContent = r.error ? '' : (r.md || '(빈 결과)');
    col.append(h, stat, pre);
    cols.appendChild(col);
  });
}

function show(i) {
  if (i < 0 || i >= pages.length) return;
  idx = i;
  const p = pages[idx];
  document.getElementById('pageImg').src = 'data:image/png;base64,' + p.image;
  document.getElementById('origLabel').textContent = '(' + p.page + '쪽, ' + (idx + 1) + '/' + pages.length + ')';
  input.value = p.page;
  document.getElementById('prev').disabled = idx === 0;
  document.getElementById('next').disabled = idx === pages.length - 1;
  renderChips();
  renderCols(p);
}

function goToPage() {
  const n = parseInt(input.value, 10);
  const i = pages.findIndex(p => p.page === n);
  if (i < 0) {
    alert('선택 목록에 없는 쪽입니다. 가능한 쪽: ' + pages.map(p => p.page).join(', '));
    input.value = pages[idx].page;
    return;
  }
  show(i);
}

document.getElementById('prev').onclick = () => show(idx - 1);
document.getElementById('next').onclick = () => show(idx + 1);
document.getElementById('go').onclick = goToPage;
input.addEventListener('keydown', e => { if (e.key === 'Enter') goToPage(); });
document.addEventListener('keydown', e => {
  if (e.target === input) return;
  if (e.key === 'ArrowLeft') show(idx - 1);
  if (e.key === 'ArrowRight') show(idx + 1);
});

show(0);
</script>
</body>
</html>
"""


if __name__ == "__main__":
    run()
