"""sample_pages.json의 100쪽을 기존 파서(Docling, CPU, OCR 끔)로 Markdown 변환한다.

저장: eval_v2/md/pNNN.md. 평가 데이터 생성용이며 RAG 인덱스에는 쓰지 않는다.
실행: venv/bin/python experiments/week2/RAG/eval_v2/parse_sample.py
"""
import io
import json
from pathlib import Path

import pymupdf
from docling.datamodel.base_models import DocumentStream, InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption

HERE = Path(__file__).resolve().parent
PDF = HERE.parent / "pdf_parser_compare" / "data" / "policy.pdf"
MD = HERE / "md"


def main() -> None:
    MD.mkdir(exist_ok=True)
    pages = json.loads((HERE / "sample_pages.json").read_text(encoding="utf-8"))["pages"]
    src = pymupdf.open(PDF)
    opts = PdfPipelineOptions()
    opts.do_ocr = False
    conv = DocumentConverter(
        allowed_formats=[InputFormat.PDF],
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)},
    )
    for p in pages:
        one = pymupdf.open()
        one.insert_pdf(src, from_page=p - 1, to_page=p - 1)
        stream = DocumentStream(name=f"p{p:03d}.pdf", stream=io.BytesIO(one.tobytes()))
        one.close()
        md = conv.convert(stream).document.export_to_markdown()
        (MD / f"p{p:03d}.md").write_text(md, encoding="utf-8")
        print(f"p{p:03d}.md {len(md)}자", flush=True)
    src.close()


if __name__ == "__main__":
    main()
