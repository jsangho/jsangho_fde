"""약관 전체(md_all/)를 '제N조' 머리 단위로 나눈 청크 units_all.jsonl. 조 머리 앞의 글은 따로 한 단위다."""
import bisect
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "chunk_compare"))
from chunk_compare import clause_at, headings, section_for, toc_sections  # noqa: E402

MD = HERE / "md_all"
OUT = HERE / "units_all.jsonl"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    files = sorted(MD.glob("p*.md"), key=lambda f: int(f.stem[1:]))
    parts, starts, page_nums, pos = [], [], [], 0
    for f in files:
        t = f.read_text(encoding="utf-8").strip()
        starts.append(pos)
        page_nums.append(int(f.stem[1:]))
        parts.append(t)
        pos += len(t) + 1
    text = "\n".join(parts)
    heads = headings(text)
    secs = toc_sections()
    bounds = sorted(set([0, len(text)] + [p for p, _ in heads]))
    rows = []
    for a, b in zip(bounds, bounds[1:]):
        body = text[a:b].strip()
        if not body:
            continue
        page = page_nums[bisect.bisect_right(starts, a) - 1]
        rows.append({"chunk_id": f"a{len(rows) + 1:04d}", "text": body, "page": page,
                     "section": section_for(page, secs), "clause": clause_at(heads, a)})
    with OUT.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    lens = sorted(len(r["text"]) for r in rows)
    print(f"쪽 {len(files)}개 → 단위 {len(rows)}개 · 길이 중앙값 {lens[len(lens)//2]}자 · 최대 {lens[-1]}자 · 조 머리 없음 {sum(1 for r in rows if not r['clause'])}개")


if __name__ == "__main__":
    main()
