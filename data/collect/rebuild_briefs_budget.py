"""예산 기준(budget_basis)을 붙이고, 예산을 넣어 브리프(input)를 다시 쓴다.

- budget_basis: 근거 문구(budget_source.snippet)에서 부가세 포함·별도·제외를 읽는다. 못 읽으면 "미확인".
- 브리프: haiku(claude-haiku-5-5)로 다시 쓴다. 예산 금액과 기준을 본문에 그대로 쓰게 하고,
  원문에 없는 정보는 넣지 않는다. 연락처는 쓰지 않는다.
- output의 나머지 필드(행사 유형, 주최 등)는 그대로 둔다.
입력/출력: data/briefs.jsonl (덮어씀, 백업은 실행 전에 따로 한다)
실행: venv/bin/python data/collect/rebuild_briefs_budget.py
"""

import json
import os
import re
import sys
import time
from pathlib import Path

import anthropic
from dotenv import load_dotenv

ROOT = Path("/home/sangho/fde")
DATA = ROOT / "data"
MODEL = "claude-haiku-5-5"
load_dotenv(ROOT / ".env")

INCL = re.compile(r"부가세\s*포함|부가가치세\s*포함|VAT\s*포함|V\.A\.T\s*포함|부가세포함", re.I)
EXCL = re.compile(r"부가세\s*별도|부가세별도|부가가치세\s*제외|VAT\s*별도|VAT별도|부가세\s*제외|부가가치세\s*별도", re.I)


def basis_of(snippet: str) -> str:
    if not snippet:
        return "미확인"
    if EXCL.search(snippet):
        return "부가세 별도(제외)"
    if INCL.search(snippet):
        return "부가세 포함"
    return "미확인"


PROMPT = """아래 공고의 정보로 행사 제안 브리프를 2~4문장으로 쓰세요. 실제 제안서처럼 자연스러운 한국어로 씁니다.

규칙:
- 아래 "확인된 정보"에 있는 내용만 쓴다. 없는 장소, 인원, 일정은 쓰지 않는다.
- 예산이 있으면 금액을 "약 X원" 대신 정확한 숫자로 쓰고, 기준(부가세 포함 또는 별도)을 함께 쓴다.
- 발주 기관명은 쓸 수 있다. 전화번호나 담당자 이름은 쓰지 않는다.
- 출력은 브리프 본문 한 덩어리만 쓴다. JSON이나 제목은 쓰지 않는다.

확인된 정보:
- 공고 제목: {title}
- 발주 기관: {organizer}
- 예산: {budget}
- 예산 기준: {basis}
- 공고 본문 발췌: {excerpt}
"""


def main():
    client = anthropic.Anthropic(api_key=os.getenv("CLAUDE_API_KEY"))
    rows = [json.loads(l) for l in (DATA / "briefs.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    raws = {}
    for l in (DATA / "raw_notices.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l)
            raws[r["url"]] = r
    for i, b in enumerate(rows, 1):
        out = b["output"]
        src = out.get("budget_source") or {}
        basis = basis_of(src.get("snippet", ""))
        if basis == "미확인" and out.get("budget_krw") and "추정가격" in src.get("snippet", ""):
            basis = "부가세 별도(제외)"
        out["budget_basis"] = basis if out.get("budget_krw") else None
        budget_txt = f"{out['budget_krw']:,}원" if out.get("budget_krw") else "확인되지 않음"
        raw = raws.get(b["source_url"], {})
        excerpt = re.sub(r"\s+", " ", raw.get("body", ""))[:1200]
        prompt = (PROMPT.replace("{title}", b["title"])
                  .replace("{organizer}", out.get("organizer") or "알 수 없음")
                  .replace("{budget}", budget_txt)
                  .replace("{basis}", basis if out.get("budget_krw") else "해당 없음")
                  .replace("{excerpt}", excerpt))
        try:
            resp = client.messages.create(model=MODEL, max_tokens=600,
                                          messages=[{"role": "user", "content": prompt}])
            text = "".join(x.text for x in resp.content if x.type == "text").strip()
            if text:
                b["input"] = text
            print(i, "ok", basis, b["title"][:30], flush=True)
        except Exception as e:
            print(i, "fail", type(e).__name__, b["title"][:30], flush=True)
        time.sleep(1.0)
    (DATA / "briefs.jsonl").write_text("\n".join(json.dumps(b, ensure_ascii=False) for b in rows) + "\n", encoding="utf-8")
    print("written", len(rows))


if __name__ == "__main__":
    main()
