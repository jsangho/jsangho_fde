"""미검증 190문항의 근거 후보를 Haiku로 뽑는다. gold.jsonl은 건드리지 않는다.

make_gold.py와 같은 방식(v3 검색 후보 20개, Haiku가 passage 번호와 근거 문장 선택)으로 고르고,
결과는 후보 파일에만 쓴다. 사람이 확인하기 전까지 verified는 붙이지 않는다.

- verbatim: Haiku가 낸 근거가 passage 원문에 글자 그대로 있는지 (make_gold 기준과 같다)
- coverage: 근거의 글자 2-gram 중 passage에 있는 비율 (원문과 조금 달라도 높게 나올 수 있다)

산출: gold_candidates190.jsonl (id, question, cand_evidence, cand_passage_text, special, verbatim, coverage)
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/propose_candidates.py
"""
import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "contest_rag_v2"))
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")

import anthropic
import make_gold as G  # 같은 프롬프트, 같은 검색 설정, 같은 모델(haiku)을 쓴다
import contest_rag_v2 as V

OUT = HERE / "gold_candidates190.jsonl"


def pick(client, question: str, passages: list[dict]) -> dict:
    # make_gold.pick은 max_tokens=600이라, 모델이 생각(thinking)에 토큰을 다 써서 답 텍스트가 비는 경우가 있었다.
    # 여기서는 한도를 올리고 텍스트 블록만 읽는다.
    body = "\n\n".join(f"[{i + 1}] {p['text']}" for i, p in enumerate(passages))
    msg = client.messages.create(
        model=G.MODEL, max_tokens=8000, system=G.SYSTEM,
        messages=[{"role": "user", "content": f"질문: {question}\n\n후보 passage:\n{body}"}])
    text = next((b.text for b in msg.content if b.type == "text"), "")
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        return {}


def bigrams(t: str) -> Counter:
    n = G.norm(t)
    return Counter(n[i:i + 2] for i in range(len(n) - 1))


def coverage(ev: str, passage: str) -> float:
    eb = bigrams(ev)
    total = sum(eb.values())
    return round(sum((eb & bigrams(passage)).values()) / total, 3) if total else 0.0


def main() -> None:
    gold = [json.loads(l) for l in (HERE / "gold.jsonl").open(encoding="utf-8")]
    todo = [g for g in gold if not g["verified"]]
    print(f"미검증 {len(todo)}문항", flush=True)

    client = anthropic.Anthropic(api_key=G.api_key())
    _, _, _, meta = V.indexes()

    def work(q):
        fused = V.rrf([V.vector_top(q["question"], G.POOL), V.bm25_top(q["question"], G.POOL)])[:G.POOL]
        passages = [{"chunk_id": c, "text": meta[c]["text"], "special": meta[c]["special"]} for c, _ in fused]
        data = pick(client, q["question"], passages)
        try:
            idx = int(data.get("passage", 0)) - 1
            ev = str(data.get("evidence", "")).strip()
        except (TypeError, ValueError):
            idx, ev = -1, ""
        if not (0 <= idx < len(passages)) or not ev:
            return {"id": q["id"], "question": q["question"], "cand_evidence": "", "cand_passage_text": "",
                    "special": "", "verbatim": False, "coverage": 0.0}
        p = passages[idx]
        return {"id": q["id"], "question": q["question"], "cand_evidence": ev,
                "cand_passage_text": p["text"], "special": p["special"],
                "verbatim": len(G.norm(ev)) >= 20 and G.norm(ev) in G.norm(p["text"]),
                "coverage": coverage(ev, p["text"])}

    with ThreadPoolExecutor(max_workers=4) as ex:
        rows = list(ex.map(work, todo))
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    n_ev = sum(1 for r in rows if r["cand_evidence"])
    n_v = sum(1 for r in rows if r["verbatim"])
    n_hi = sum(1 for r in rows if r["coverage"] >= 0.7)
    print(f"후보 있음 {n_ev}/{len(rows)}, 원문 일치 {n_v}, coverage>=0.7 {n_hi}", flush=True)


if __name__ == "__main__":
    main()
