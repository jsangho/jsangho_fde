"""조 단위 청크마다 Claude Haiku(claude-haiku-5-5)로 질문을 만든다. 정답은 그 단위 하나다.

- 질문 스타일: 약관 용어를 그대로 쓴 질문 / 일상어로 바꾼 질문 / 숫자·기간·단서(예외)를 묻는 질문
- 단위 본문만 보고 답할 수 있는 질문만 만들게 한다.
- API 키는 프로젝트 .env의 CLAUDE_API_KEY에서만 읽는다(값은 출력하지 않는다).
출력: eval_gen.json  (id, question, gold)
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV = HERE.parents[3] / ".env"
UNITS = HERE / "units.jsonl"
OUT = HERE / "eval_gen.json"
MODEL = "claude-haiku-5-5"  # CLAUDE.md: 개발 중 Claude API는 haiku만 사용


def api_key() -> str:
    for line in ENV.read_text(encoding="utf-8").splitlines():
        if line.startswith("CLAUDE_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("CLAUDE_API_KEY가 .env에 없습니다.")


def count_for(unit: dict) -> int:
    return 12 if len(unit["text"]) > 3000 else 8


PROMPT = """아래는 보험 약관의 한 조항(또는 조항 앞부분)입니다. 이 본문만 읽고 답할 수 있는 질문을 {n}개 만드세요.

규칙:
- 질문은 보험 가입자가 실제로 물을 법한 자연스러운 한국어로 쓰세요.
- 약관 용어를 그대로 쓴 질문을 약 1/3, 일상어로 바꿔 쓴 질문을 약 1/3, 숫자·기간·한도·예외(단서)를 묻는 질문을 나머지로 하세요.
- 본문에 없는 정보가 필요한 질문은 만들지 마세요.
- 질문끼리 내용이 겹치지 않게 하세요.
- 출력은 JSON 배열만 쓰세요. 예: [{{"question": "..."}}, ...]

[조항]
{text}
"""


def ask(text: str, n: int) -> list[str]:
    body = json.dumps({
        "model": MODEL,
        "max_tokens": 6000,
        "messages": [{"role": "user", "content": PROMPT.format(n=n, text=text)}],
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages", data=body,
        headers={"x-api-key": api_key(), "anthropic-version": "2023-06-01", "content-type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        reply = json.loads(r.read().decode("utf-8"))
    raw = "".join(b.get("text", "") for b in reply["content"] if b.get("type") == "text")
    m = re.search(r"\[.*\]", raw, re.S)
    items = json.loads(m.group(0))
    return [i["question"].strip() for i in items if i.get("question", "").strip()]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    units = [json.loads(l) for l in UNITS.open(encoding="utf-8")]
    out, n = [], 0
    for u in units:
        qs = ask(u["text"], count_for(u))
        for q in qs:
            n += 1
            out.append({"id": f"g{n:03d}", "question": q, "gold": [u["chunk_id"]], "clause": u["clause"]})
        print(f"{u['chunk_id']} {u['clause'][:20] or '(조 머리 없음)'}: {len(qs)}개")
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"총 {len(out)}개 → {OUT}")


if __name__ == "__main__":
    main()
