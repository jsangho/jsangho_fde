"""[실험] passage에 특약명·조항 머리말을 붙인 버전.\n\nHaiku가 후보 20개(v3 청크, RRF 상위 20)를 보고 근거 passage 순서를 고른다. 고르지 않은 나머지는 mmarco 점수 순서로 채운다.

모델: claude-haiku-5-5 (프로젝트 규칙). 키는 .env의 CLAUDE_API_KEY에서만 읽는다.
입력: ../tune/mmarco_cache.json(후보와 mmarco 점수), v3 청크.
산출: llm_gold60.json (평가셋 60문항, 채점 형식), raw 응답은 llm_raw_gold60.json.
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/llm/llm_rerank.py [--all]
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
RAG = EVAL.parent
MODEL = "claude-haiku-5-5"
ALL = "--all" in sys.argv
TOP = 5

def api_key() -> str:
    for line in (HERE.parents[4] / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith("CLAUDE_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"')
    raise SystemExit("CLAUDE_API_KEY 없음")

chunks = {}
for line in (RAG / "contest_rag_v2/rerank/v3/chunks_v3.jsonl").open(encoding="utf-8"):
    r = json.loads(line)
    chunks[r["chunk_id"]] = r
cache = json.loads((EVAL / "tune/mmarco_cache.json").read_text(encoding="utf-8"))
gold = [json.loads(l) for l in (EVAL / "gold.jsonl").open(encoding="utf-8")]
qtext = {g["id"]: g["question"] for g in gold}
template = json.loads((RAG / "submission_template.json").read_text(encoding="utf-8"))["results"]
ids = [t["id"] for t in template] if ALL else [g["id"] for g in gold if g["verified"]]
qtext = {t["id"]: t["question"] for t in template}

SYSTEM = ("너는 보험 약관 검색 결과를 고르는 심사관이다. 질문에 답하는 근거 문장이 들어 있는 passage를 가장 우선해서 고른다. "
          "질문이 특정 특약을 말하면 그 특약의 조항을 우선한다. 근거가 없는 passage는 뒤로 보낸다. "
          "답은 JSON 한 개만 출력한다: {\"ranking\": [가장 근거가 좋은 번호부터 최대 10개]}")

def rrf_pool(qid):
    info = cache[qid]
    vec = sorted([c for c in info if info[c]["vec"]], key=lambda c: info[c]["vec"])
    bm = sorted([c for c in info if info[c]["bm"]], key=lambda c: info[c]["bm"])
    score = {}
    for lst in (vec, bm):
        for r, c in enumerate(lst, 1):
            score[c] = score.get(c, 0) + 1 / (60 + r)
    return sorted(score, key=lambda c: -score[c])[:20]

def ask(client, qid):
    pool = rrf_pool(qid)
    body = "\n\n".join(f"[{i + 1}] [특약: {chunks[c].get('special') or '없음'} / 조항: {chunks[c].get('clause') or '없음'}]\n{chunks[c]['text']}"
                        for i, c in enumerate(pool))
    msg = client.messages.create(model=MODEL, max_tokens=4000, system=SYSTEM,
                                 messages=[{"role": "user", "content": f"질문: {qtext[qid]}\n\n후보:\n{body}"}])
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
    info = cache[qid]
    rest = sorted([c for c in pool if c not in order], key=lambda c: -info[c]["mm"])
    picked = []
    for c in order + rest:
        t = chunks[c]["text"]
        if any(t == chunks[p]["text"] for p in picked):
            continue
        picked.append(c)
        if len(picked) == TOP:
            break
    return [chunks[c]["text"] for c in picked]

if __name__ == "__main__":
    client = anthropic.Anthropic(api_key=api_key())
    with ThreadPoolExecutor(max_workers=4) as ex:
        outs = list(ex.map(lambda q: ask(client, q), ids))
    raw = {q: {"ranking": rk, "text": t} for q, _, rk, t in outs}
    results = []
    for q, pool, rk, _ in outs:
        results.append({"id": q, "question": qtext[q], "contexts": final_contexts(q, pool, rk)})
    name = "hdr_all.json" if ALL else "hdr_gold60.json"
    (HERE / name).write_text(json.dumps({"results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / ("raw_" + name)).write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")
    print("완료", name, len(results), flush=True)
