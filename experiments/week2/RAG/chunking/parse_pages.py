"""0단계: policy.pdf 36~45쪽을 Docling(CPU, OCR 끔, 기본 파이프라인)으로 Markdown 변환.

저장: chunking/md/p036.md ~ p045.md (1-based 쪽 번호)
실행: venv/bin/python experiments/week2/RAG/chunking/parse_pages.py
"""

from __future__ import annotations

import io
from pathlib import Path

import pymupdf
from docling.datamodel.base_models import DocumentStream, InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption

HERE = Path(__file__).resolve().parent
PDF_PATH = HERE.parent / "pdf_parser_compare" / "data" / "policy.pdf"
MD_DIR = HERE / "md"
PAGES = range(36, 46)  # 36~45쪽


def main() -> None:
    MD_DIR.mkdir(parents=True, exist_ok=True)
    src = pymupdf.open(PDF_PATH)

    opts = PdfPipelineOptions()
    opts.do_ocr = False  # VLM·OCR 없이 기본 레이아웃·표 모델만
    converter = DocumentConverter(
        allowed_formats=[InputFormat.PDF],
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)},
    )

    for page_no in PAGES:
        one = pymupdf.open()
        one.insert_pdf(src, from_page=page_no - 1, to_page=page_no - 1)
        stream = DocumentStream(name=f"p{page_no:03d}.pdf", stream=io.BytesIO(one.tobytes()))
        one.close()
        md = converter.convert(stream).document.export_to_markdown()
        out = MD_DIR / f"p{page_no:03d}.md"
        out.write_text(md, encoding="utf-8")
        print(f"p{page_no:03d}.md  {len(md)}자")

    src.close()


if __name__ == "__main__":
    main()
