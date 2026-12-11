"""[실험] 점수 방식 바꾸기: 위치 합치기(posmerge) 상위 10개를 Haiku가 각각 0~3점으로 채점한다.

목록 순위 대신 후보마다 근거 적합도를 따로 매기므로, 후보끼리 비교하는 편향을 줄인다.
- 후보: llm_hdr_posmerge의 두 순위(원래·뒤집은)를 RRF식으로 합친 상위 10개 (raw_posmerge_{ids}.json 재사용, 추가 호출 없음)
- 호출: 문항당 1회 (후보 10개의 점수를 한 번에 JSON으로 받는다)
- 정렬: 점수 내림차순, 같은 점수는 합치기 순서. 상위 10개 뒤에는 합치기 순서 나머지를 붙인다.
산출: ptw_{ids}.json (제출 형식), raw_ptw_{ids}.json (점수 원문)
모델: claude-haiku-5-5. 실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/llm/llm_hdr_pointwise.py [--ids gold_combined|template]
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
import llm_hdr as L  # chunks, api_key
import llm_hdr_pool40 as P  # MODEL, cache30(k40)
import llm_hdr_posmerge as M  # merge(), 기존 합치기 결과를 재사용

TOP = 5
CAND = 10

SYSTEM = ("너는 보험 약관 검색 결과를 채점하는 심사관이다. 질문에 대해 각 passage가 근거가 되는지 따로 0~3점으로 매긴다. "
          "3: 질문의 조건(대상, 기간, 금액, 비율, 예외 등)에 직접 답하는 문장이 있고, 질문이 말한 특약·조항과 맞는다. "
          "2: 관련 조항이지만 답 문장이 일부만 있다. "
          "1: 주제만 조금 비슷하다. "
          "0: 무관하거나 질문과 다른 특약이다. "
          "답은 JSON 한 개만 출력한다: {\"scores\": {\"1\": 점수, \"2\": 점수, ...}}")


def score_call(client, qtext, order):
    body = "\n\n".join(f"[{i + 1}] [특약: {L.chunks[c].get('special') or '없음'} / 조항: {L.chunks[c].get('clause') or '없음'}]\n{L.chunks[c]['text']}"
                        for i, c in enumerate(order))
    msg = client.messages.create(model=P.MODEL, max_tokens=4000, system=SYSTEM,
                                 messages=[{"role": "user", "content": f"질문: {qtext}\n\n후보:\n{body}"}])
    text = next((b.text for b in msg.content if b.type == "text"), "")
    m = re.search(r"\{.*\}", text, re.S)
    scores = {}
    try:
        raw = json.loads(m.group(0))["scores"] if m else {}
        for k, v in raw.items():
            i = int(k) - 1
            if 0 <= i < len(order):
                scores[order[i]] = float(v)
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        scores = {}
    return scores, text


def build(order):
    picked, texts = [], set()
    for c in order:
        t = L.chunks[c]["text"]
        if t in texts:
            continue
        texts.add(t)
        picked.append(t)
        if len(picked) == TOP:
            break
    return picked


def main() -> None:
    which = sys.argv[sys.argv.index("--ids") + 1] if "--ids" in sys.argv else "gold_combined"
    if which == "template":
        rows = json.loads((EVAL.parent / "submission_template.json").read_text(encoding="utf-8"))["results"]
    else:
        rows = [json.loads(l) for l in (EVAL / f"{which}.jsonl").open(encoding="utf-8")]
    qtext = {r["id"]: r["question"] for r in rows}
    posraw = json.loads((HERE / f"raw_posmerge_{which}.json").read_text(encoding="utf-8"))
    client = anthropic.Anthropic(api_key=L.api_key())

    cands = {}
    for qid in qtext:
        merged = M.merge(posraw[qid]["fwd"], posraw[qid]["rev"])
        cands[qid] = merged

    def run(qid):
        top = cands[qid][:CAND]
        scores, text = score_call(client, qtext[qid], top)
        return qid, top, scores, text

    with ThreadPoolExecutor(max_workers=4) as ex:
        outs = list(ex.map(run, list(qtext)))

    results, raw = [], {}
    for qid, top, scores, text in outs:
        pos = {c: i for i, c in enumerate(cands[qid])}
        ordered = sorted(top, key=lambda c: (-scores.get(c, 0), pos[c]))
        rest = [c for c in cands[qid] if c not in top]
        info = P.cache30[qid]
        rest += sorted([c for c in P.rrf_pool30(qid) if c not in cands[qid]], key=lambda c: -info[c]["mm"])
        results.append({"id": qid, "question": qtext[qid], "contexts": build(ordered + rest)})
        raw[qid] = {"scores": {str(c): scores.get(c) for c in top}, "text": text}
    (HERE / f"ptw_{which}.json").write_text(json.dumps({"results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / f"raw_ptw_{which}.json").write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")
    empty = sum(1 for v in raw.values() if not v["scores"])
    print("완료", which, len(results), "점수 없음:", empty, flush=True)


if __name__ == "__main__":
    main()
