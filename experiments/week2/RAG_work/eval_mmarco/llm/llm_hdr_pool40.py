"""[실험] Haiku 후보 풀을 20개에서 30개로 넓힌 v1 머리말 순위.

v1(llm_hdr.py)과 같은 프롬프트, 같은 머리말, 같은 조립 방식을 쓰고, 후보 수만 30으로 바꾼다.
후보 점수는 tune/mmarco_cache_k40.json(벡터·BM25 각 Top-30, mmarco 점수)을 쓴다.

실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/llm/llm_hdr_pool30.py [--ids gold_combined|template]
산출: hdr40_{ids}.json (제출 형식), raw_hdr40_{ids}.json (순위 원문)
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

import os

import anthropic
import llm_hdr as L  # chunks, SYSTEM(v1 프롬프트), api_key를 그대로 쓴다

# 기본 haiku. 환경변수 CLAUDE_MODEL_RAG로 바꿀 수 있다 (CLAUDE.md 예외 규칙, 2026-12-03).
MODEL = os.environ.get("CLAUDE_MODEL_RAG", "claude-haiku-5-5")
POOL = 40
TOP = 5
cache30 = json.loads((EVAL / "tune/mmarco_cache_k40.json").read_text(encoding="utf-8"))


def rrf_pool30(qid):
    info = cache30[qid]
    vec = sorted([c for c in info if info[c]["vec"]], key=lambda c: info[c]["vec"])
    bm = sorted([c for c in info if info[c]["bm"]], key=lambda c: info[c]["bm"])
    score = {}
    for lst in (vec, bm):
        for r, c in enumerate(lst, 1):
            score[c] = score.get(c, 0) + 1 / (60 + r)
    return sorted(score, key=lambda c: -score[c])[:POOL]


def ask(client, qid, qtext):
    pool = rrf_pool30(qid)
    body = "\n\n".join(f"[{i + 1}] [특약: {L.chunks[c].get('special') or '없음'} / 조항: {L.chunks[c].get('clause') or '없음'}]\n{L.chunks[c]['text']}"
                        for i, c in enumerate(pool))
    msg = client.messages.create(model=MODEL, max_tokens=8000, system=L.SYSTEM,
                                 messages=[{"role": "user", "content": f"질문: {qtext}\n\n후보:\n{body}"}])
    text = next((b.text for b in msg.content if b.type == "text"), "")
    m = re.search(r"\{.*\}", text, re.S)
    try:
        rk = json.loads(m.group(0))["ranking"] if m else []
    except (json.JSONDecodeError, KeyError, TypeError):
        rk = []
    return qid, pool, rk, text


def final_contexts(qid, pool, rk):
    order = []
    for n in rk:
        try:
            i = int(n) - 1
        except (TypeError, ValueError):
            continue
        if 0 <= i < len(pool) and pool[i] not in order:
            order.append(pool[i])
    info = cache30[qid]
    rest = sorted([c for c in pool if c not in order], key=lambda c: -info[c]["mm"])
    picked = []
    for c in order + rest:
        t = L.chunks[c]["text"]
        if any(t == L.chunks[p]["text"] for p in picked):
            continue
        picked.append(c)
        if len(picked) == TOP:
            break
    return [L.chunks[c]["text"] for c in picked]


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
    raw = {q: {"ranking": rk, "text": t} for q, _, rk, t in outs}
    results = [{"id": q, "question": qtext[q], "contexts": final_contexts(q, pool, rk)} for q, pool, rk, _ in outs]
    (HERE / f"hdr40_{which}.json").write_text(json.dumps({"results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / f"raw_hdr40_{which}.json").write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")
    print("완료", which, len(results), "빈 순위:", sum(1 for v in raw.values() if not v["ranking"]), flush=True)


if __name__ == "__main__":
    main()
