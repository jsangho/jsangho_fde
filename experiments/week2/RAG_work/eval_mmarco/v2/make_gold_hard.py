"""어려운 평가셋 만들기: 후보를 v2 청크와 v3 청크에서 각각 20개씩 모아 섞고, Haiku가 근거 문장을 고른다.

- 출력 한도 4000(이전 600은 생각에 토큰을 다 써서 답이 비었다). 근거는 원문과 글자 단위로 맞아야 한다.
- 특약 혼동 표시: 근거가 되는 것과 같은 2-gram 70% 이상을 담으면서 다른 특약에 속한 passage가 있으면 hard=True.
산출: gold_hard.jsonl (id, question, evidence, special, verified, hard)
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/v2/make_gold_hard.py
"""
import json
import re
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
RAG = EVAL.parent
ROOT = HERE.parents[4]
V2 = RAG / "contest_rag_v2"
sys.path.insert(0, str(V2))
sys.stdout.reconfigure(encoding="utf-8")
import contest_rag_v2 as V
sys.path.insert(0, str(EVAL))
import score as S

MODEL = "claude-haiku-5-5"
K = 20
TEMPLATE = RAG / "submission_template.json"


def api_key() -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith("CLAUDE_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"')
    raise SystemExit("CLAUDE_API_KEY 없음")


SYSTEM = ("너는 보험 약관 평가셋을 만드는 검수자다. 질문에 답하는 근거 문장을 후보 passage 중에서 찾는다. "
          "근거는 passage 원문에서 글자 그대로 복사한 1~2문장이어야 한다. 바꾸거나 요약하지 않는다. "
          "질문이 특정 특약을 말하면 그 특약의 조항을 고른다. 근거가 없으면 빈 문자열을 낸다. "
          "답은 JSON 한 개만 출력한다: {\"passage\": 번호, \"evidence\": \"복사한 문장\"}")


def collect(question: str) -> list[dict]:
    """현재 설정된 인덱스에서 벡터·BM25 상위 K개를 모아 passage 목록을 만든다."""
    _, _, _, meta = V.indexes()
    fused = V.rrf([V.vector_top(question, K), V.bm25_top(question, K)])[:K]
    return [{"text": meta[c]["text"], "special": meta[c].get("special", ""), "src": ""} for c, _ in fused]


def main() -> None:
    client = anthropic.Anthropic(api_key=api_key())
    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))["results"]

    # v3 후보
    V.CHUNKS = V2 / "rerank/v3/chunks_v3.jsonl"
    V.DB_DIR = V2 / "rerank/v3/chroma_db_v3"
    V.indexes.cache_clear()
    pool3 = {q["id"]: collect(q["question"]) for q in template}
    for ps in pool3.values():
        for p in ps:
            p["src"] = "v3"

    # v2 후보
    V.CHUNKS = V2 / "chunks_v2.jsonl"
    V.DB_DIR = V2 / "chroma_db_v2"
    V.indexes.cache_clear()
    pool2 = {q["id"]: collect(q["question"]) for q in template}
    for ps in pool2.values():
        for p in ps:
            p["src"] = "v2"

    def work(q):
        mixed = pool3[q["id"]] + pool2[q["id"]]
        seen, passages = set(), []
        for p in mixed:  # 같은 글자의 passage는 한 번만 보여 준다
            if p["text"] not in seen:
                seen.add(p["text"])
                passages.append(p)
        body = "\n\n".join(f"[{i + 1}] {p['text']}" for i, p in enumerate(passages))
        msg = client.messages.create(model=MODEL, max_tokens=4000, system=SYSTEM,
                                     messages=[{"role": "user", "content": f"질문: {q['question']}\n\n후보 passage:\n{body}"}])
        text = next((b.text for b in msg.content if b.type == "text"), "")
        m = re.search(r"\{.*\}", text, re.S)
        try:
            data = json.loads(m.group(0)) if m else {}
            idx = int(data.get("passage", 0)) - 1
            ev = str(data.get("evidence", "")).strip()
        except (json.JSONDecodeError, TypeError, ValueError):
            idx, ev = -1, ""
        ok = 0 <= idx < len(passages) and len(S.norm(ev)) >= 20 and S.norm(ev) in S.norm(passages[idx]["text"])
        hard = False
        if ok:
            gb = S.bigrams(ev)
            tot = sum(gb.values())
            for p in passages:
                cov = sum((gb & S.bigrams(p["text"])).values()) / tot if tot else 0
                if cov >= S.THRESH and p["special"] != passages[idx]["special"]:
                    hard = True  # 같은 내용이 다른 특약에도 있다
                    break
        return {"id": q["id"], "question": q["question"], "evidence": ev if ok else "",
                "special": passages[idx]["special"] if ok else "", "verified": ok, "hard": hard}

    with ThreadPoolExecutor(max_workers=4) as ex:
        rows = list(ex.map(work, template))
    (HERE / "gold_hard.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    v = [r for r in rows if r["verified"]]
    print({"total": len(rows), "verified": len(v), "hard": sum(r["hard"] for r in v)}, flush=True)


if __name__ == "__main__":
    main()
