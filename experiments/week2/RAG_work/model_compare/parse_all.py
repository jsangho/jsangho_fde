"""약관 전체(1~294쪽)를 Docling(CPU, OCR 끔)으로 파싱해 md_all/pNNN.md로 저장한다. 이미 있는 쪽은 건너뛴다."""
import io
import sys
from pathlib import Path

import pymupdf
from docling.datamodel.base_models import DocumentStream, InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption

HERE = Path(__file__).resolve().parent
PDF = HERE.parent / "pdf_parser_compare" / "data" / "policy.pdf"
OUT = HERE / "md_all"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(exist_ok=True)
    opts = PdfPipelineOptions()
    opts.do_ocr = False
    conv = DocumentConverter(allowed_formats=[InputFormat.PDF],
                             format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})
    src = pymupdf.open(PDF)
    for p in range(1, src.page_count + 1):
        out = OUT / f"p{p:03d}.md"
        if out.exists():
            continue
        one = pymupdf.open()
        one.insert_pdf(src, from_page=p - 1, to_page=p - 1)
        stream = DocumentStream(name=f"p{p:03d}.pdf", stream=io.BytesIO(one.tobytes()))
        one.close()
        out.write_text(conv.convert(stream).document.export_to_markdown(), encoding="utf-8")
        if p % 25 == 0:
            print(f"{p}/{src.page_count}", flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main()
