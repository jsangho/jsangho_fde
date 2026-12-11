"""[실험 2] 판정 프롬프트 바꾸기 (모델 Haiku 그대로).
기존 pointwise와 같은 후보(상위 10개)를 쓰되, 각 후보마다 질문의 조건이 문단에 있는지 짧게 인용한 뒤 0~3점을 매긴다.
- 인용(quote)이 없으면 답 문장이 없다고 보고 점수를 낮춘다는 규칙을 프롬프트에 넣었다.
- 출력: {"items": [{"n": 번호, "quote": "...", "score": 점수}]}
산출: raw_ev_{ids}.json (점수 원문), 평가는 eval_ev.py가 한다.
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/llm/llm_hdr_ptw_evidence.py [--ids gold_combined]
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")

import anthropic
import llm_hdr as L
import llm_hdr_pool40 as P
import llm_hdr_posmerge as M
import llm_hdr_pointwise as PW

CAND = 10
SYSTEM = (
    "너는 보험 약관 검색 결과를 채점하는 심사관이다. 먼저 질문이 묻는 조건(대상, 기간, 금액, 비율, 예외 등)을 정리하라. "
    "그다음 각 후보 문단마다 그 조건에 답하는 문장을 문단에서 그대로 찾아 quote에 적어라. "
    "찾지 못하면 quote는 빈 문자열로 둔다. 점수 기준: "
    "3 = quote가 있고 질문이 말한 특약·조항과 맞는다. "
    "2 = 관련 조항이지만 답의 일부만 quote로 찾았다. "
    "1 = 주제만 비슷하고 quote가 없다. "
    "0 = 무관하거나 질문과 다른 특약이다. "
    "답은 JSON 한 개만 출력한다: {\"items\": [{\"n\": 번호, \"quote\": \"문단에서 옮긴 짧은 문장 또는 빈 문자열\", \"score\": 0~3}]}"
)


def score_call(client, qtext, order):
    body = "\n\n".join(
        f"[{i + 1}] [특약: {L.chunks[c].get('special') or '없음'} / 조항: {L.chunks[c].get('clause') or '없음'}]\n{L.chunks[c]['text']}"
        for i, c in enumerate(order))
    msg = client.messages.create(model=P.MODEL, max_tokens=6000, system=SYSTEM,
                                 messages=[{"role": "user", "content": f"질문: {qtext}\n\n후보:\n{body}"}])
    text = next((b.text for b in msg.content if b.type == "text"), "")
    m = re.search(r"\{.*\}", text, re.S)
    scores = {}
    try:
        items = json.loads(m.group(0))["items"] if m else []
        for it in items:
            i = int(it["n"]) - 1
            if 0 <= i < len(order):
                scores[order[i]] = float(it["score"])
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        scores = {}
    return scores, text


def main() -> None:
    which = sys.argv[sys.argv.index("--ids") + 1] if "--ids" in sys.argv else "gold_combined"
    if which == "template":
        rows = json.loads((EVAL.parent / "submission_template.json").read_text(encoding="utf-8"))["results"]
    else:
        rows = [json.loads(l) for l in (EVAL / f"{which}.jsonl").open(encoding="utf-8")]
    qtext = {r["id"]: r["question"] for r in rows}
    posraw = json.loads((HERE / f"raw_posmerge_{which}.json").read_text(encoding="utf-8"))
    client = anthropic.Anthropic(api_key=L.api_key())
    cands = {q: M.merge(posraw[q]["fwd"], posraw[q]["rev"]) for q in qtext}

    def run(qid):
        top = cands[qid][:CAND]
        scores, text = score_call(client, qtext[qid], top)
        return qid, scores, text

    with ThreadPoolExecutor(max_workers=4) as ex:
        outs = list(ex.map(run, list(qtext)))
    raw = {qid: {"scores": {c: s for c, s in scores.items()}, "text": text} for qid, scores, text in outs}
    out = HERE / f"raw_ev_{which}.json"
    out.write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")
    print("written", out, len(raw))


if __name__ == "__main__":
    main()
