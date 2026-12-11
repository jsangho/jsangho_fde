"""긴 조항 단위 청크 만들기: 36~45쪽을 '제N조' 머리 단위로 나눈다(조 머리 앞의 글은 따로 한 단위).

출력: units.jsonl (chunk_id, text, page, section, clause). compare_models.py의 --chunks로 쓴다.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "chunk_compare"))
from chunk_compare import build_combined, clause_at, headings, section_for, toc_sections  # noqa: E402

OUT = HERE / "units.jsonl"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    text, page_starts, pages = build_combined()
    secs = toc_sections()
    heads = headings(text)
    bounds = sorted(set([0, len(text)] + [p for p, _ in heads]))
    rows = []
    for a, b in zip(bounds, bounds[1:]):
        body = text[a:b].strip()
        if not body:
            continue
        page = pages[max(i for i, s in enumerate(page_starts) if s <= a)]
        rows.append({
            "chunk_id": f"u{len(rows) + 1:02d}",
            "text": body,
            "page": page,
            "section": section_for(page, secs),
            "clause": clause_at(heads, a),
        })
    with OUT.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    for r in rows:
        print(r["chunk_id"], f"p{r['page']}", len(r["text"]), "자", "|", r["clause"][:40] or "(조 머리 없음)")


if __name__ == "__main__":
    main()
