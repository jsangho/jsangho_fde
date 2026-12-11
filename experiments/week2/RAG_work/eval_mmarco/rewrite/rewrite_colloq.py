"""일상어 → 약관 용어 사전으로 검색문 다시 쓰기 (Haiku). 질문 원문은 바꾸지 않고, 검색문에 약관 용어를 더한다.
사전 용어는 모두 약관 청크에 실제로 나오는 말만 쓴다(확인: chunks_v3 검색).
산출: rewrites_colloq.json (대회 250문항)
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/rewrite/rewrite_colloq.py
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
RAG = EVAL.parent
sys.path.insert(0, str(EVAL / "llm"))
sys.stdout.reconfigure(encoding="utf-8")
import anthropic
import llm_hdr as L

MODEL = "claude-haiku-5-5"
SYSTEM = (
    "너는 보험 약관 검색어를 만드는 사람이다. 고객의 질문을 한 문장의 검색문으로 쓴다. "
    "검색문은 질문의 핵심어를 그대로 두고, 약관에 쓰이는 용어를 덧붙인다. 아래 대응을 참고한다: "
    "'이익 나눠주는 돈', '돈 나눠주나' -> 계약자배당 / "
    "'중간에 해약', '낸 돈 안 돌아옴' -> 해약환급금 / "
    "'미리 받을 수 있는 돈', '먼저 받는 돈' -> 가지급 보험금 / "
    "'돈을 못 주겠다', '안 주는 이유', '거절' -> 지급하지 않는 사유, 면책 / "
    "'다친 길이', '장해 판단' -> 장해지급률 / "
    "'빌릴 수 있나' -> 대출 / "
    "'다시 살리는' -> 계약의 부활, 효력회복 / "
    "'깎여 나오나' -> 감액 / "
    "'며칠 안에' -> 영업일 지급기한. "
    "답은 JSON 한 개만 출력한다: {\"query\": \"검색문\"}"
)


def main() -> None:
    tmpl = json.loads((RAG / "submission_template.json").read_text(encoding="utf-8"))["results"]
    client = anthropic.Anthropic(api_key=L.api_key())

    def ask(q):
        msg = client.messages.create(model=MODEL, max_tokens=400, system=SYSTEM,
                                     messages=[{"role": "user", "content": f"질문: {q['question']}"}])
        text = next((b.text for b in msg.content if b.type == "text"), "")
        m = re.search(r"\{.*\}", text, re.S)
        try:
            rw = str(json.loads(m.group(0)).get("query", "")).strip() if m else ""
        except (json.JSONDecodeError, TypeError):
            rw = ""
        return q["id"], rw or q["question"]

    with ThreadPoolExecutor(max_workers=4) as ex:
        outs = dict(ex.map(ask, tmpl))
    (HERE / "rewrites_colloq.json").write_text(json.dumps(outs, ensure_ascii=False, indent=1), encoding="utf-8")
    print("rewrites", len(outs), flush=True)


if __name__ == "__main__":
    main()
