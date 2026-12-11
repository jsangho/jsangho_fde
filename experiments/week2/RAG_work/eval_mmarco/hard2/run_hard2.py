"""hard2 질문으로 파이프라인을 처음부터 돌려 제출 형식 파일을 만든다(검색 + Haiku 순위).

- rrf: 검색만(Haiku 없음), nohdr: Haiku(원문만), hdr: Haiku(특약·조항 머리말 포함)
산출: hard2_rrf.json, hard2_nohdr.json, hard2_hdr.json
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/hard2/run_hard2.py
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
ROOT = HERE.parents[4]
V2 = RAG / "contest_rag_v2"
sys.path.insert(0, str(V2))
sys.path.insert(0, str(EVAL / "llm"))
sys.stdout.reconfigure(encoding="utf-8")
import contest_rag_v2 as V
import llm_hdr as L  # SYSTEM 프롬프트와 api_key만 쓴다

MODEL = "claude-haiku-5-5"
K = 20
V.CHUNKS = V2 / "rerank/v3/chunks_v3.jsonl"
V.DB_DIR = V2 / "rerank/v3/chroma_db_v3"
_, _, _, meta = V.indexes()
gold = [json.loads(l) for l in (HERE / "hard2_gold.jsonl").open(encoding="utf-8")]


def pool_for(q):
    fused = V.rrf([V.vector_top(q, K), V.bm25_top(q, K)])[:K]
    return [c for c, _ in fused]


def ask(client, q, pool, header):
    if header:
        body = "\n\n".join(f"[{i + 1}] [특약: {meta[c].get('special') or '없음'} / 조항: {meta[c].get('clause') or '없음'}]\n{meta[c]['text']}"
                           for i, c in enumerate(pool))
    else:
        body = "\n\n".join(f"[{i + 1}] {meta[c]['text']}" for i, c in enumerate(pool))
    msg = client.messages.create(model=MODEL, max_tokens=4000, system=L.SYSTEM,
                                 messages=[{"role": "user", "content": f"질문: {q}\n\n후보:\n{body}"}])
    text = next((b.text for b in msg.content if b.type == "text"), "")
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0))["ranking"] if m else []
    except (json.JSONDecodeError, KeyError, TypeError):
        return []


def contexts(pool, rk):
    order = []
    for n in rk:
        try:
            i = int(n) - 1
        except (TypeError, ValueError):
            continue
        if 0 <= i < len(pool) and pool[i] not in order:
            order.append(pool[i])
    picked, texts = [], set()
    for c in order + [c for c in pool if c not in order]:
        t = meta[c]["text"]
        if t in texts:
            continue
        texts.add(t)
        picked.append(t)
        if len(picked) == 5:
            break
    return picked


if __name__ == "__main__":
    client = anthropic.Anthropic(api_key=L.api_key())
    pools = {g["id"]: pool_for(g["question"]) for g in gold}
    rrf_out = [{"id": g["id"], "question": g["question"], "contexts": contexts(pools[g["id"]], [])} for g in gold]
    (HERE / "hard2_rrf.json").write_text(json.dumps({"results": rrf_out}, ensure_ascii=False, indent=1), encoding="utf-8")
    for name, header in [("nohdr", False), ("hdr", True)]:
        with ThreadPoolExecutor(max_workers=4) as ex:
            rks = list(ex.map(lambda g: ask(client, g["question"], pools[g["id"]], header), gold))
        out = [{"id": g["id"], "question": g["question"], "contexts": contexts(pools[g["id"]], rk)} for g, rk in zip(gold, rks)]
        (HERE / f"hard2_{name}.json").write_text(json.dumps({"results": out}, ensure_ascii=False, indent=1), encoding="utf-8")
        print("완료", name, flush=True)
