"""0단계: policy.pdf 36~45쪽을 Docling(CPU, OCR 끔, 기본 파이프라인)으로 파싱해 md/pNNN.md로 저장한다."""
import io
import sys
from pathlib import Path

import pymupdf
from docling.datamodel.base_models import DocumentStream, InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption

HERE = Path(__file__).resolve().parent
PDF = HERE.parent / "pdf_parser_compare" / "data" / "policy.pdf"
MD_DIR = HERE / "md"
PAGES = range(36, 46)  # 1-based, 36~45쪽


def make_converter():
    opts = PdfPipelineOptions()
    opts.do_ocr = False
    return DocumentConverter(
        allowed_formats=[InputFormat.PDF],
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)},
    )


def main():
    MD_DIR.mkdir(exist_ok=True)
    src = pymupdf.open(PDF)
    conv = make_converter()
    for p in PAGES:
        one = pymupdf.open()
        one.insert_pdf(src, from_page=p - 1, to_page=p - 1)
        stream = DocumentStream(name=f"p{p:03d}.pdf", stream=io.BytesIO(one.tobytes()))
        one.close()
        md = conv.convert(stream).document.export_to_markdown()
        out = MD_DIR / f"p{p:03d}.md"
        out.write_text(md, encoding="utf-8")
        print(f"p{p:03d}.md  {len(md)}자")
    src.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
