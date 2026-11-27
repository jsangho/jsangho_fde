"""행사 제안이 아닌 공고를 표시한다(삭제하지 않음). 제외 사유를 함께 기록한다.

규칙(제목 기준, 순서대로 첫 번째 일치를 사유로 기록):
- 공사·설치·시공·건립·유지관리: 시설·장비 공사나 유지관리 용역
- 납본·수집 대행, 온라인홍보, 옥외광고, 등록대행: 행사 운영이 아닌 용역
실행: venv/bin/python data/collect/mark_exclusions.py
"""

import json
from pathlib import Path

RAW = Path("/home/sangho/fde/data/raw_notices.jsonl")
RULES = [
    ("공사", "시설·장비 공사"),
    ("설치", "시설·장비 설치"),
    ("시공", "시공"),
    ("건립", "시설 건립 조사"),
    ("유지관리", "유지관리 용역"),
    ("납본", "납본·수집 용역"),
    ("수집 대행", "수집 대행"),
    ("온라인홍보", "온라인 홍보 용역"),
    ("옥외광고", "옥외광고 용역"),
    ("등록대행", "등록 대행 용역"),
]


def reason(title: str):
    for key, why in RULES:
        if key in title:
            return why
    return None


def main():
    rows = [json.loads(l) for l in RAW.read_text(encoding="utf-8").splitlines() if l.strip()]
    for r in rows:
        why = reason(r.get("title", ""))
        r["include"] = why is None
        r["exclude_reason"] = why
    RAW.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    inc = sum(r["include"] for r in rows)
    print(f"total {len(rows)}, include {inc}, exclude {len(rows) - inc}")
    for r in rows:
        if not r["include"]:
            print("  제외:", r["title"][:45], "|", r["exclude_reason"])


if __name__ == "__main__":
    main()
