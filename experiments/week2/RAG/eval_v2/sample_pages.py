"""policy.pdf 전체(294쪽)에서 100쪽을 시드 고정으로 뽑아 sample_pages.json에 저장한다.

실행: venv/bin/python experiments/week2/RAG/eval_v2/sample_pages.py
"""
import json
import random
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
PDF = HERE.parent / "pdf_parser_compare" / "data" / "policy.pdf"
SEED = 2028
N = 100

doc = pymupdf.open(PDF)
total = doc.page_count
doc.close()
pages = sorted(random.Random(SEED).sample(range(1, total + 1), N))
(HERE / "sample_pages.json").write_text(
    json.dumps({"seed": SEED, "total_pages": total, "pages": pages}, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print("total", total, "sampled", len(pages), pages[:10], "...")
