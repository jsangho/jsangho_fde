"""[실험] 1위 판단을 높이는 Haiku 순위 v2 (llm_hdr.py의 후보 풀·머리말·최종 조립은 그대로 쓴다).

v1 대비 변경: 시스템 프롬프트만 바꾼다.
- 1단계: 질문이 묻는 조건(대상, 기간, 금액, 예외 등)에 직접 답하는 문장이 있는지 먼저 본다.
- 2단계: 질문이 말한 특약명과 조항이 맞는지 확인한다.
- 3단계: 답 문장이 가장 많이 맞는 passage를 1위로 둔다. 비슷하면 질문 단어가 더 많이 겹치는 쪽.
모델: claude-haiku-5-5. max_tokens는 생각 토큰을 감안해 8000으로 둔다.

실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/llm/llm_hdr_v2.py [--ids gold_combined|template]
산출: hdr_v2_{ids}.json (제출 형식), raw_hdr_v2_{ids}.json (순위 원문)
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")

import anthropic
import llm_hdr as L  # 후보 풀, 머리말 형식, 최종 조립(final_contexts)은 v1과 같다

MODEL = "claude-haiku-5-5"

SYSTEM_V2 = (
    "너는 보험 약관 검색 결과를 고르는 심사관이다. 가장 중요한 것은 1위다. "
    "판단 순서: "
    "(1) 질문이 묻는 조건(대상, 기간, 금액, 비율, 예외, 절차 등)에 직접 답하는 문장이 passage에 있는지 본다. "
    "(2) 질문이 말한 특약명과 조항이 passage의 [특약]·[조항] 머리말과 맞는지 확인한다. 맞지 않으면 뒤로 보낸다. "
    "(3) 답 문장을 가진 passage가 여럿이면 질문 단어와 조건이 더 많이 맞는 쪽을 앞에 둔다. "
    "답 문장이 없는 passage는 관련이 있어도 답 문장이 있는 passage 뒤로 보낸다. "
    "답은 JSON 한 개만 출력한다: {\"ranking\": [가장 근거가 좋은 번호부터 최대 10개]}"
)


def ask_v2(client, qid, qtext):
    pool = L.rrf_pool(qid)
    body = "\n\n".join(
        f"[{i + 1}] [특약: {L.chunks[c].get('special') or '없음'} / 조항: {L.chunks[c].get('clause') or '없음'}]\n{L.chunks[c]['text']}"
        for i, c in enumerate(pool))
    msg = client.messages.create(
        model=MODEL, max_tokens=8000, system=SYSTEM_V2,
        messages=[{"role": "user", "content": f"질문: {qtext}\n\n후보:\n{body}"}])
    text = next((b.text for b in msg.content if b.type == "text"), "")
    m = re.search(r"\{.*\}", text, re.S)
    try:
        rk = json.loads(m.group(0))["ranking"] if m else []
    except (json.JSONDecodeError, KeyError, TypeError):
        rk = []
    return qid, pool, rk, text


def main() -> None:
    which = sys.argv[sys.argv.index("--ids") + 1] if "--ids" in sys.argv else "gold_combined"
    if which == "template":
        rows = json.loads((HERE.parent.parent / "submission_template.json").read_text(encoding="utf-8"))["results"]
    else:
        rows = [json.loads(l) for l in (HERE.parent / f"{which}.jsonl").open(encoding="utf-8")]
    qtext = {r["id"]: r["question"] for r in rows}
    ids = [r["id"] for r in rows]
    client = anthropic.Anthropic(api_key=L.api_key())
    with ThreadPoolExecutor(max_workers=4) as ex:
        outs = list(ex.map(lambda q: ask_v2(client, q, qtext[q]), ids))
    raw = {q: {"ranking": rk, "text": t} for q, _, rk, t in outs}
    results = [{"id": q, "question": qtext[q], "contexts": L.final_contexts(q, pool, rk)} for q, pool, rk, _ in outs]
    (HERE / f"hdr_v2_{which}.json").write_text(json.dumps({"results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / f"raw_hdr_v2_{which}.json").write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")
    print("완료", which, len(results), "빈 순위:", sum(1 for v in raw.values() if not v["ranking"]), flush=True)


if __name__ == "__main__":
    main()
