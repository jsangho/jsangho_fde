"""외부 평가셋 2: 정책 chunk에서 고객 말투 질문을 만든다(정답 = 그 chunk, 근거 = Haiku가 고른 원문 문장).

ext(1)과 다른 점
- 라벨이 검색 후보에서 나오지 않는다. 질문을 만들 때 쓴 chunk가 곧 정답이다. 그래서 파이프라인 후보나 TF-IDF 후보에 맞춘 편향이 없다.
- 질문은 약관 표현을 그대로 쓰지 않도록 지시한다(어려운 질문).
- 검증: 근거 문장이 chunk 원문에 글자 그대로 있어야 한다.
- 표본: 무작위 150개 chunk(시드 고정). 특약명이 있는 chunk와 없는 chunk를 섞는다.
한계: 질문을 만든 모델이 chunk를 보므로 완전히 독립은 아니다. 대회 점수로 최종 확인한다.

모델: claude-haiku-5-5. 산출: ext2.jsonl (id, question, evidence, special, passage_text, chunk_id, verified), ext2_stats.json
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/ext2/build_eval_ext2.py
"""
import json
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAG = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "llm"))
sys.stdout.reconfigure(encoding="utf-8")

import anthropic
import llm_hdr as L

MODEL = "claude-haiku-5-5"
N = 150
SEED = 2026

SYSTEM = ("너는 보험 고객의 질문을 흉내 내는 작성자다. 주어진 약관 passage의 내용에 답할 수 있는 고객 질문 한 개를 만든다. "
          "질문은 고객이 실제로 묻는 말투로 쓰고, 약관의 용어(예: 감액 기간 및 비율, 지급사유)를 그대로 쓰지 않는다. "
          "그리고 passage 안에서 질문의 답이 되는 문장 하나를 글자 그대로 복사한다. "
          "답은 JSON 한 개만 출력한다: {\"question\": \"질문\", \"evidence\": \"원문 문장\"}")


def norm(t):
    return re.sub(r"\s+", "", t)


def main():
    chunks = [c for c in map(json.loads, (RAG / "contest_rag_v2/rerank/v3/chunks_v3.jsonl").open(encoding="utf-8"))
              if len(c["text"]) >= 120]
    random.Random(SEED).shuffle(chunks)
    sample = chunks[:N]
    client = anthropic.Anthropic(api_key=L.api_key())

    def ask(i):
        c = sample[i]
        msg = client.messages.create(model=MODEL, max_tokens=1500, system=SYSTEM,
                                     messages=[{"role": "user", "content": f"passage:\n{c['text']}"}])
        text = next((b.text for b in msg.content if b.type == "text"), "")
        m = re.search(r"\{.*\}", text, re.S)
        try:
            obj = json.loads(m.group(0)) if m else {}
            q = str(obj.get("question", "")).strip()
            ev = str(obj.get("evidence", "")).strip()
        except (json.JSONDecodeError, TypeError):
            q, ev = "", ""
        ok = bool(q) and bool(ev) and len(norm(ev)) >= 10 and norm(ev) in norm(c["text"])
        return {"id": f"x{i + 1:03d}", "question": q, "evidence": ev, "special": c.get("special", ""),
                "passage_text": c["text"], "chunk_id": c["chunk_id"], "verified": ok}

    with ThreadPoolExecutor(max_workers=4) as ex:
        rows = list(ex.map(ask, range(len(sample))))
    (HERE / "ext2.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    v = sum(r["verified"] for r in rows)
    stats = {"total": len(rows), "verified": v, "model": MODEL, "seed": SEED, "chunks_min_len": 120}
    (HERE / "ext2_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(stats, flush=True)


if __name__ == "__main__":
    main()
