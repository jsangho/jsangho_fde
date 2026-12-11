"""평가셋 만들기: 질문마다 v3 검색 후보 20개 중에서 Haiku가 근거 문장을 고르고, 원문과 글자 단위로 맞는지 확인한다.

산출: gold.jsonl (id, question, evidence, special, passage_text), gold_stats.json
모델: claude-haiku-5-5 (CLAUDE.md). API 키는 .env의 CLAUDE_API_KEY에서만 읽는다.
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/make_gold.py
"""
import json
import re
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
V2 = ROOT / "experiments/week2/RAG_work/contest_rag_v2"
sys.path.insert(0, str(V2))
sys.stdout.reconfigure(encoding="utf-8")

import anthropic
import contest_rag_v2 as V

MODEL = "claude-haiku-5-5"
POOL = 20
TEMPLATE = ROOT / "experiments/week2/RAG_work/submission_template.json"
V.CHUNKS = V2 / "rerank/v3/chunks_v3.jsonl"
V.DB_DIR = V2 / "rerank/v3/chroma_db_v3"


def api_key() -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith("CLAUDE_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"')
    raise SystemExit("CLAUDE_API_KEY 없음")


def norm(t: str) -> str:
    return re.sub(r"[\s\W_]+", "", unicodedata.normalize("NFKC", t))


SYSTEM = (
    "너는 보험 약관 질의응답 평가셋을 만드는 검수자다. 질문에 답하는 근거가 되는 문장을 후보 passage에서 찾는다. "
    "근거는 passage 원문에서 글자 그대로 복사한 1~2문장이어야 하며, 바꾸거나 요약하지 않는다. "
    "질문이 특정 특약을 말하면 그 특약의 조항을 고른다. 근거가 없으면 빈 문자열을 낸다. "
    "답은 JSON 한 개만 출력한다: {\"passage\": 번호, \"evidence\": \"복사한 문장\"}"
)


def pick(client, question: str, passages: list[dict]) -> dict:
    body = "\n\n".join(f"[{i + 1}] {p['text']}" for i, p in enumerate(passages))
    msg = client.messages.create(
        model=MODEL, max_tokens=600, system=SYSTEM,
        messages=[{"role": "user", "content": f"질문: {question}\n\n후보 passage:\n{body}"}])
    text = next((b.text for b in msg.content if b.type == "text"), "")
    m = re.search(r"\{.*\}", text, re.S)
    try:
        data = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        return {}
    return data


def main() -> None:
    client = anthropic.Anthropic(api_key=api_key())
    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))["results"]
    _, _, _, meta = V.indexes()

    def work(q):
        fused = V.rrf([V.vector_top(q["question"], POOL), V.bm25_top(q["question"], POOL)])[:POOL]
        passages = [{"chunk_id": c, "text": meta[c]["text"], "special": meta[c]["special"]} for c, _ in fused]
        data = pick(client, q["question"], passages)
        try:
            idx = int(data.get("passage", 0)) - 1
            ev = str(data.get("evidence", "")).strip()
        except (TypeError, ValueError):
            idx, ev = -1, ""
        ok = 0 <= idx < len(passages) and len(norm(ev)) >= 20 and norm(ev) in norm(passages[idx]["text"])
        return {"id": q["id"], "question": q["question"], "evidence": ev if ok else "",
                "special": passages[idx]["special"] if ok else "",
                "passage_text": passages[idx]["text"] if ok else "", "verified": ok}

    with ThreadPoolExecutor(max_workers=4) as ex:
        rows = list(ex.map(work, template))
    out = HERE / "gold.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    stats = {"total": len(rows), "verified": sum(r["verified"] for r in rows)}
    (HERE / "gold_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(stats, flush=True)


if __name__ == "__main__":
    main()
