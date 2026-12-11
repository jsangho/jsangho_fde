"""[실험] 위치 편향 줄이기: 같은 후보(pool40)를 원래 순서와 뒤집은 순서로 두 번 순위를 매기고 합친다.

같은 호출 두 번으로 두 결과를 만든다.
- posfwd_{ids}.json: 원래 순서 한 번만 쓴 결과 (대조군)
- posmerge_{ids}.json: 두 순위를 RRF식(1/(60+순위))으로 합친 결과
- raw_posmerge_{ids}.json: 두 순위 원문
조립은 llm_hdr_pool40.final_contexts와 같은 방식(고르지 않은 후보는 mmarco 점수 순서)을 쓴다.

모델: claude-haiku-5-5 (프로젝트 규칙). 실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/llm/llm_hdr_posmerge.py [--ids gold_combined|template]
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
import llm_hdr as L  # chunks, SYSTEM(v1), api_key
import llm_hdr_pool40 as P  # rrf_pool30(후보 40), cache30(k40 mmarco 점수), MODEL

TOP = 5


def rank_call(client, qtext, order):
    body = "\n\n".join(f"[{i + 1}] [특약: {L.chunks[c].get('special') or '없음'} / 조항: {L.chunks[c].get('clause') or '없음'}]\n{L.chunks[c]['text']}"
                        for i, c in enumerate(order))
    msg = client.messages.create(model=P.MODEL, max_tokens=8000, system=L.SYSTEM,
                                 messages=[{"role": "user", "content": f"질문: {qtext}\n\n후보:\n{body}"}])
    text = next((b.text for b in msg.content if b.type == "text"), "")
    m = re.search(r"\{.*\}", text, re.S)
    try:
        rk = json.loads(m.group(0))["ranking"] if m else []
    except (json.JSONDecodeError, KeyError, TypeError):
        rk = []
    out = []
    for n in rk:
        try:
            i = int(n) - 1
        except (TypeError, ValueError):
            continue
        if 0 <= i < len(order) and order[i] not in out:
            out.append(order[i])
    return out, text


def ask(client, qid, qtext):
    pool = P.rrf_pool30(qid)
    fwd, t1 = rank_call(client, qtext, pool)
    rev, t2 = rank_call(client, qtext, list(reversed(pool)))
    return qid, pool, fwd, rev, t1, t2


def build(qid, pool, order):
    info = P.cache30[qid]
    rest = sorted([c for c in pool if c not in order], key=lambda c: -info[c]["mm"])
    picked, texts = [], set()
    for c in order + rest:
        t = L.chunks[c]["text"]
        if t in texts:
            continue
        texts.add(t)
        picked.append(t)
        if len(picked) == TOP:
            break
    return picked


def merge(fwd, rev):
    score = {}
    for lst in (fwd, rev):
        for pos, c in enumerate(lst, 1):
            score[c] = score.get(c, 0) + 1 / (60 + pos)
    return sorted(score, key=lambda c: (-score[c], fwd.index(c) if c in fwd else 99))


def main() -> None:
    which = sys.argv[sys.argv.index("--ids") + 1] if "--ids" in sys.argv else "gold_combined"
    if which == "template":
        rows = json.loads((EVAL.parent / "submission_template.json").read_text(encoding="utf-8"))["results"]
    else:
        rows = [json.loads(l) for l in (EVAL / f"{which}.jsonl").open(encoding="utf-8")]
    qtext = {r["id"]: r["question"] for r in rows}
    client = anthropic.Anthropic(api_key=L.api_key())
    with ThreadPoolExecutor(max_workers=4) as ex:
        outs = list(ex.map(lambda q: ask(client, q, qtext[q]), list(qtext)))
    fwd_res, merge_res, raw = [], [], {}
    for qid, pool, fwd, rev, t1, t2 in outs:
        fwd_res.append({"id": qid, "question": qtext[qid], "contexts": build(qid, pool, fwd)})
        merged = merge(fwd, rev)
        merge_res.append({"id": qid, "question": qtext[qid], "contexts": build(qid, pool, merged)})
        raw[qid] = {"fwd": fwd, "rev": rev, "text_fwd": t1, "text_rev": t2}
    (HERE / f"posfwd_{which}.json").write_text(json.dumps({"results": fwd_res}, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / f"posmerge_{which}.json").write_text(json.dumps({"results": merge_res}, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / f"raw_posmerge_{which}.json").write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")
    print("완료", which, len(merge_res), flush=True)


if __name__ == "__main__":
    main()
