"""포함(include=true)된 공고에서 행사 브리프와 구조화 출력을 만든다.

입력: data/raw_notices.jsonl (마스킹된 본문, 첨부 텍스트)
출력: data/briefs.jsonl  {"input": 자연어 브리프, "output": {...}, "source_url": ..., "license": ...}
      data/failed.jsonl  (추가) 생성 실패 건
모델: claude-haiku-5-5 (프로젝트 규칙: 개발 중 API는 haiku만 사용)
실행: venv/bin/python data/collect/make_briefs.py [LIMIT]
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
LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else None

load_dotenv(ROOT / ".env")

PROMPT = """아래는 공개 입찰공고 원문입니다. 개인 연락처와 담당자 이름은 이미 [PHONE], [NAME]으로 가려져 있습니다.
이 공고가 설명하는 행사 또는 행사 운영 과업을 읽고, 아래 JSON만 출력하세요. 다른 설명은 쓰지 마세요.

규칙:
- 원문에 없는 정보는 null 또는 빈 배열로 둔다. 추측하지 않는다.
- event_type: "공연", "체험", "판매", "기타" 중 하나. 행사 성격이 여러 개면 가장 중심이 되는 것을 고른다.
- venue: 장소명(없으면 null). guests: 인원 숫자(없으면 null). budget_krw: 예산 원 단위 정수(없거나 불명확하면 null).
- equipment: 필요한 장비 목록(없으면 []). organizer: 발주 기관명(없으면 null).
- contact: 항상 "[PHONE]" 또는 null로 둔다. 실제 번호를 쓰지 않는다.
- input: 이 공고의 내용을 사용자가 행사 제안서처럼 자연스럽게 적은 2~4문장의 브리프. 기관명은 쓸 수 있으나 [NAME], [PHONE] 같은 표시는 그대로 두거나 생략한다.

출력 형식:
{"input": "...", "output": {"event_type": "...", "venue": null, "guests": null, "budget_krw": null, "equipment": [], "organizer": null, "contact": null}}

공고 제목: {title}
공고 본문(앞부분):
{body}

첨부 텍스트(있으면 앞부분):
{attach}
"""


def parse_json(text: str):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("JSON 없음")
    return json.loads(m.group(0))


def main():
    client = anthropic.Anthropic(api_key=os.getenv("CLAUDE_API_KEY"))
    rows = [json.loads(l) for l in (DATA / "raw_notices.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = [r for r in rows if r.get("include", True)]
    if LIMIT:
        rows = rows[:LIMIT]
    briefs, fails = [], []
    for r in rows:
        prompt = (PROMPT.replace("{title}", r["title"])
                  .replace("{body}", r.get("body", "")[:3000])
                  .replace("{attach}", (r.get("attachment_text") or "")[:2000] or "(없음)"))
        try:
            resp = client.messages.create(model=MODEL, max_tokens=1200,
                                          messages=[{"role": "user", "content": prompt}])
            text = "".join(b.text for b in resp.content if b.type == "text")
            obj = parse_json(text)
            out = obj.get("output", {})
            out["contact"] = "[PHONE]" if "[PHONE]" in r.get("body", "") else None
            briefs.append({"input": obj["input"], "output": out, "source_url": r["url"],
                           "source": r["source"], "title": r["title"], "license": r.get("license")})
            print("ok", r["title"][:40], flush=True)
        except Exception as e:
            fails.append({"url": r["url"], "reason": f"브리프 생성 실패: {type(e).__name__}"})
            print("fail", r["title"][:40], type(e).__name__, flush=True)
        time.sleep(1.0)
    with (DATA / "briefs.jsonl").open("w", encoding="utf-8") as f:
        for b in briefs:
            f.write(json.dumps(b, ensure_ascii=False) + "\n")
    with (DATA / "failed.jsonl").open("a", encoding="utf-8") as f:
        for x in fails:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    print(f"done: briefs {len(briefs)}, failed {len(fails)}")


if __name__ == "__main__":
    main()
