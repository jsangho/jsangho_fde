"""아주 어려운 평가셋(hard2) 만들기.

1) v3 청크 중 특약이 다른 두 passage가 거의 같은 문구를 가진 쌍을 찾는다(2-gram 자카드 0.4 이상).
2) 한쪽 passage(A)마다 Haiku가 질문을 만든다: A의 특약명을 넣고, A 문구를 그대로 쓰지 않고 바꿔 말한다.
   근거 문장은 A 원문에서 그대로 복사하게 한다.
3) 검증: 근거가 A 원문에 글자 단위로 있고, 질문에 특약명이 들어 있어야 통과.
산출: hard2_gold.jsonl (score.py 형식, 전부 hard=True)
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/hard2/build_hard2.py
"""
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
RAG = EVAL.parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(EVAL))
sys.stdout.reconfigure(encoding="utf-8")
import score as S

MODEL = "claude-haiku-5-5"
N = 150
random.seed(7)


def api_key() -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith("CLAUDE_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"')
    raise SystemExit("CLAUDE_API_KEY 없음")


def pick_pairs(chunks: list[dict]) -> list[dict]:
    bis = [S.bigrams(c["text"]) for c in chunks]
    keys = [set(b) for b in bis]
    out, used = [], set()
    order = list(range(len(chunks)))
    random.shuffle(order)
    for i in order:
        a = chunks[i]
        if not a.get("special") or i in used:
            continue
        for j in range(len(chunks)):
            b = chunks[j]
            if j == i or not b.get("special") or b["special"] == a["special"]:
                continue
            inter = len(keys[i] & keys[j])
            union = len(keys[i] | keys[j]) or 1
            if inter / union >= 0.4:
                out.append({"A": a, "B": b})
                used.add(i)
                break
        if len(out) >= N:
            break
    return out


PROMPT = ("너는 보험 약관 시험 문제를 만든다. 아래 passage를 근거로 질문 하나를 만든다. "
          "규칙: 1) 질문에 특약명 '{special}'을 그대로 넣는다. 2) passage의 문장을 그대로 베끼지 말고, 단어를 바꿔 말한다. "
          "3) 근거 문장은 passage에서 글자 그대로 복사한 1~2문장이다. "
          "답은 JSON 한 개만 출력한다: {{\"question\": \"...\", \"evidence\": \"...\"}}\n\n"
          "특약명: {special}\n\npassage:\n{text}")


def core(name: str) -> str:
    return S.norm(name.split("(")[0])


def main() -> None:
    client = anthropic.Anthropic(api_key=api_key())
    chunks = [json.loads(l) for l in (RAG / "contest_rag_v2/rerank/v3/chunks_v3.jsonl").open(encoding="utf-8")]
    pairs = pick_pairs(chunks)
    print("쌍", len(pairs), flush=True)

    import re

    def work(p):
        A = p["A"]
        msg = client.messages.create(model=MODEL, max_tokens=4000,
                                     messages=[{"role": "user", "content": PROMPT.format(special=A["special"], text=A["text"])}])
        text = next((b.text for b in msg.content if b.type == "text"), "")
        m = re.search(r"\{.*\}", text, re.S)
        try:
            d = json.loads(m.group(0)) if m else {}
        except json.JSONDecodeError:
            d = {}
        q, ev = str(d.get("question", "")).strip(), str(d.get("evidence", "")).strip()
        ok = (len(S.norm(ev)) >= 20 and S.norm(ev) in S.norm(A["text"]) and bool(q)
              and core(A["special"]) in S.norm(q))
        return {"id": f"h{len(q_ids_holder)}", "question": q, "evidence": ev if ok else "",
                "special": A["special"], "verified": ok, "hard": True, "passage_id": A["chunk_id"]}

    q_ids_holder = []
    with ThreadPoolExecutor(max_workers=4) as ex:
        rows = list(ex.map(work, pairs))
    kept = []
    for r in rows:
        if r["verified"]:
            r["id"] = f"h{len(kept) + 1:03d}"
            kept.append(r)
    (HERE / "hard2_gold.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in kept), encoding="utf-8")
    print({"made": len(rows), "verified": len(kept)}, flush=True)


if __name__ == "__main__":
    main()
