"""2번 실험: 1위와 2위 점수가 같은 질문만 Haiku가 두 passage를 직접 비교한다(앞뒤 순서를 바꿔 두 번).
- 두 번 모두 같은 passage를 고르면 그 순서로 바꾸고, 엇갈리면 기존 순서를 유지한다.
- 평가: gold_combined 216문항(verified), score.py와 같은 hit 기준.
- 점수(0~3)는 llm/raw_ptw_gold_combined.json을 그대로 쓴다.
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/pairwise_eval.py
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAG = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "llm"))
sys.stdout.reconfigure(encoding="utf-8")

import anthropic
import llm_hdr as L
import score as S

MODEL = "claude-haiku-5-5"
SYSTEM = ("너는 보험 약관 검색 결과를 비교하는 심사관이다. 질문에 더 직접적으로 답하는 문단을 고른다. "
          "조건(대상, 기간, 금액, 비율, 예외)에 답하는 문장이 있는지, 질문이 말한 특약·조항과 맞는지를 본다. "
          "답은 JSON 한 개만 출력한다: {\"winner\": \"A\"} 또는 {\"winner\": \"B\"}")

gold = [json.loads(l) for l in (HERE / "gold_combined.jsonl").open(encoding="utf-8")]
gold = [g for g in gold if g.get("verified", True)]
raw = json.loads((HERE / "llm/raw_ptw_gold_combined.json").read_text(encoding="utf-8"))
text_special = S.load_text_specials()
specials = {S.special_core(s) for s in set(text_special.values()) if s}
chunks = {}
for line in (RAG / "contest_rag_v2/rerank/v3/chunks_v3.jsonl").open(encoding="utf-8"):
    d = json.loads(line)
    chunks[d["chunk_id"]] = d

client = anthropic.Anthropic(api_key=L.api_key())


def hit(g, cid):
    text = chunks[cid]["text"]
    gb = S.bigrams(g["evidence"])
    total = sum(gb.values())
    cov = sum((gb & S.bigrams(text)).values()) / total if total else 0
    if cov < S.THRESH:
        return False
    named = [s for s in specials if s and s in S.norm(g["question"])]
    if named and g["special"]:
        return text_special.get(text, "") == g["special"]
    return True


def ask(question, first, second):
    body = f"질문: {question}\n\n[A]\n{chunks[first]['text']}\n\n[B]\n{chunks[second]['text']}"
    msg = client.messages.create(model=MODEL, max_tokens=200, system=SYSTEM,
                                 messages=[{"role": "user", "content": body}])
    text = next((b.text for b in msg.content if b.type == "text"), "")
    m = re.search(r"\{.*\}", text, re.S)
    try:
        w = json.loads(m.group(0))["winner"]
    except (AttributeError, KeyError, json.JSONDecodeError, TypeError):
        return None
    return first if w == "A" else second if w == "B" else None


def run(g):
    rec = raw.get(g["id"])
    if not rec:
        return g, None, 0
    sc = {c: float(v) for c, v in rec["scores"].items() if c in chunks}
    cands = list(sc)
    pos = {c: i for i, c in enumerate(cands)}
    order = sorted(cands, key=lambda c: (-sc[c], pos[c]))
    if len(order) < 2 or sc[order[0]] - sc[order[1]] >= 1:
        return g, order, 0
    a, b = order[0], order[1]
    w1 = ask(g["question"], a, b)
    w2 = ask(g["question"], b, a)
    calls = 2
    if w1 == a and w2 == a:
        return g, order, calls
    if w1 == b and w2 == b:
        return g, [b, a] + order[2:], calls
    return g, order, calls


def metrics(orders):
    mrr = h1 = h5 = n = 0
    for g, order in orders:
        top = order[:5]
        rank = next((i + 1 for i, c in enumerate(top) if hit(g, c)), None)
        n += 1
        if rank:
            mrr += 1 / rank
            h5 += 1
            h1 += rank == 1
    return n, mrr / n, h1 / n, h5 / n


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=4) as ex:
        outs = list(ex.map(run, gold))
    base_orders = []
    pair_orders = []
    total_calls = 0
    changed = 0
    for g, order, calls in outs:
        if order is None:
            continue
        total_calls += calls
        cands = list(raw[g["id"]]["scores"].keys())
        pos = {c: i for i, c in enumerate(cands)}
        sc = {c: float(v) for c, v in raw[g["id"]]["scores"].items() if c in chunks}
        base = sorted([c for c in sc], key=lambda c: (-sc[c], pos[c]))
        base_orders.append((g, base))
        pair_orders.append((g, order))
        changed += order[:2] != base[:2]
    n, m, a, b = metrics(base_orders)
    print(f"base: n={n} MRR@5={m:.4f} Hit@1={a:.4f} Hit@5={b:.4f}")
    n, m, a, b = metrics(pair_orders)
    print(f"pairwise: n={n} MRR@5={m:.4f} Hit@1={a:.4f} Hit@5={b:.4f}")
    print(f"API calls={total_calls}, top-2 changed={changed}")
