"""4단계: 36~45쪽 전체를 조(제n조) 단위로 자른 뒤, 조 안에서 고정 길이(200자, 40자 겹침)로 나눠 chunks.jsonl 저장.

한 줄 형식: chunk_id, text, page, section, clause
- page: 청크가 시작하는 쪽
- section: 그 쪽이 속한 PDF 목차의 관
- clause: 청크가 속한 조항(번호·제목). 첫 조문 앞 글처럼 조항을 알 수 없으면 빈 문자열.
실행: venv/bin/python experiments/week2/RAG/chunking/build_chunks.py
"""

from __future__ import annotations

import json
from pathlib import Path

import chunk_lib as L

HERE = Path(__file__).resolve().parent
OUT = HERE / "chunks.jsonl"
PAGES = range(36, 46)


def main() -> None:
    text, offsets = L.load_pages(PAGES)
    starts = L.article_starts(text)
    # 조 경계: 첫 조문 앞 글(있을 때)과 각 조문 구간
    bounds = ([0] if not starts or starts[0] > 0 else []) + starts
    records = []
    n = 0
    for i, seg_start in enumerate(bounds):
        seg_end = bounds[i + 1] if i + 1 < len(bounds) else len(text)
        seg = text[seg_start:seg_end].strip()
        if not seg:
            continue
        # 공백 제거로 시작 위치가 밀렸을 수 있어 원문에서 다시 찾는다.
        seg_start = text.find(seg, seg_start)
        for ch in L.fixed_chunks(seg):
            abs_chunk = L.Chunk(ch.text, seg_start + ch.start)
            meta = L.metadata_for(text, abs_chunk, offsets)
            n += 1
            records.append({
                "chunk_id": f"c{n:04d}",
                "text": ch.text,
                "page": meta["page"],
                "section": meta["section"],
                "clause": meta["clause"],
            })

    with OUT.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    no_clause = sum(1 for r in records if not r["clause"])
    clauses = len({r["clause"] for r in records if r["clause"]})
    print(f"조 {len(starts)}개, 청크 {len(records)}개, 조항 있음 {len(records) - no_clause}, 없음 {no_clause}, 고유 조항 {clauses}")
    print(f"저장: {OUT}")


if __name__ == "__main__":
    main()
