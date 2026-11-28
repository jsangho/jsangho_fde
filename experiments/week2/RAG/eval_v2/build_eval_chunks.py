"""eval_v2/md의 Markdown을 리프 섹션 단위로 자른다(평가 문제 생성용, RAG 인덱스에는 쓰지 않음).

- 리프 섹션: 하위 제목이 없는 제목 블록. 제목 줄부터 다음 제목 줄 전까지 본문.
  다음 제목이 더 깊은 단계이면 하위 섹션이 있으므로 리프가 아니다(그 본문은 제외).
- 제목 앞 글(제목 없는 첫 블록)도 리프로 본다.
- 40자 미만 청크는 버린다(질문을 만들 내용이 없음).
- 결과: eval_chunks.jsonl (chunk_id, page, heading, text).
- 무작위 40개: sample_chunks.json (시드 고정).

실행: venv/bin/python experiments/week2/RAG/eval_v2/build_eval_chunks.py
"""
import json
import random
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
MD = HERE / "md"
MIN_CHARS = 40
SEED = 2028
N_SAMPLE = 40
HEAD = re.compile(r"^(#{1,6})\s+(.*)$")


def leaves_of_page(page: int, text: str) -> list[dict]:
    lines = text.splitlines()
    heads = [(i, len(m.group(1)), m.group(2).strip()) for i, l in enumerate(lines) if (m := HEAD.match(l))]
    out = []
    bounds = []
    if not heads or heads[0][0] > 0:
        bounds.append((0, None, ""))  # 제목 앞 글
    bounds += heads
    for k, (start, level, title) in enumerate(bounds):
        end = bounds[k + 1][0] if k + 1 < len(bounds) else len(lines)
        if level is not None and k + 1 < len(bounds) and bounds[k + 1][1] is not None and bounds[k + 1][1] > level:
            continue  # 하위 제목이 있는 부모는 리프가 아님
        body = "\n".join(lines[start:end]).strip()
        if len(body) < MIN_CHARS:
            continue
        out.append({"page": page, "heading": title, "text": body})
    return out


def main() -> None:
    pages = json.loads((HERE / "sample_pages.json").read_text(encoding="utf-8"))["pages"]
    chunks = []
    for p in pages:
        f = MD / f"p{p:03d}.md"
        if not f.exists():
            continue
        for leaf in leaves_of_page(p, f.read_text(encoding="utf-8")):
            leaf["chunk_id"] = f"e{p:03d}-{len([c for c in chunks if c['page'] == p]) + 1:02d}"
            chunks.append(leaf)
    with (HERE / "eval_chunks.jsonl").open("w", encoding="utf-8") as fh:
        for c in chunks:
            fh.write(json.dumps(c, ensure_ascii=False) + "\n")
    sample = random.Random(SEED).sample(chunks, min(N_SAMPLE, len(chunks)))
    (HERE / "sample_chunks.json").write_text(json.dumps(sample, ensure_ascii=False, indent=2), encoding="utf-8")
    pages_with = len({c["page"] for c in chunks})
    print(f"쪽 {len(pages)}개 중 청크가 있는 쪽 {pages_with}개, 리프 청크 {len(chunks)}개, 샘플 {len(sample)}개")
    print("샘플 쪽:", sorted({c["page"] for c in sample}))


if __name__ == "__main__":
    main()
