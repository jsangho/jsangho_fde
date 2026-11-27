"""제안서 파일에서 글자를 뽑는다. 지원: .txt, .md, .csv, .xlsx, .pdf (글자가 들어 있는 PDF만).

HWP, DOCX는 지원하지 않는다. 스캔한 PDF는 글자가 없어서 거절한다(OCR은 하지 않는다).
"""

import csv
import io
from pathlib import Path

MAX_BYTES = 5 * 1024 * 1024
MAX_TEXT_CHARS = 6000
SUPPORTED = (".txt", ".md", ".csv", ".xlsx", ".pdf")


def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp949"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ValueError("글자 인코딩을 읽지 못했습니다. UTF-8 또는 CP949로 저장해 주세요.")


def extract_text(filename: str, data: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED:
        raise ValueError(f"지원하지 않는 파일 형식입니다. ({', '.join(SUPPORTED)})")
    if len(data) > MAX_BYTES:
        raise ValueError("파일이 5MB보다 큽니다.")

    if ext in (".txt", ".md"):
        text = _decode(data)
    elif ext == ".csv":
        rows = csv.reader(io.StringIO(_decode(data)))
        text = "\n".join(" | ".join(c.strip() for c in row if c.strip()) for row in rows)
    elif ext == ".xlsx":
        from openpyxl import load_workbook

        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        lines = []
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                cells = [str(v).strip() for v in row if v is not None and str(v).strip()]
                if cells:
                    lines.append(" | ".join(cells))
        text = "\n".join(lines)
    else:  # .pdf
        from pypdf import PdfReader

        try:
            reader = PdfReader(io.BytesIO(data))
            text = "\n".join((page.extract_text() or "") for page in reader.pages)
        except Exception:  # 손상된 PDF는 서버 오류 대신 안내 문구로 돌려준다
            raise ValueError("PDF를 읽지 못했습니다. 파일이 손상되었거나 암호가 걸려 있을 수 있습니다.")

    text = "\n".join(line.rstrip() for line in text.splitlines() if line.strip()).strip()
    if not text:
        raise ValueError("파일에서 글자를 찾지 못했습니다. 스캔한 문서라면 글자가 있는 파일로 다시 저장해 주세요.")
    return text[:MAX_TEXT_CHARS]
