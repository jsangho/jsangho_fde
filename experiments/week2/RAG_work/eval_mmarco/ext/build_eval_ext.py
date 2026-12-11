"""외부 평가셋 만들기: 대회 템플릿 실제 질문 250개에 근거 문장을 Haiku로 고른다.

기존 평가셋(gold_combined)과 다른 점
- 후보는 파이프라인(e5 벡터 + kiwi BM25 + mmarco)과 다른 방식인 문자 n-gram TF-IDF Top-60에서 뽑는다.
  그래서 파이프라인이 고른 후보 풀에 맞춰 정답을 고르는 편향을 줄인다.
- 라벨 기준은 근거 문장이 청크 원문에 글자 그대로 있어야 한다(verbatim 검사). 원문에 없으면 버린다.
- 근거가 없는 질문은 제외한다(verified=false로 기록만 하고 평가에서는 뺀다).

모델: claude-haiku-5-5 (CLAUDE.md, 개발 중 API 기본값). 키는 .env의 CLAUDE_API_KEY에서만 읽는다.
산출: ext_eval.jsonl (id, question, evidence, special, passage_text, chunk_id, verified), ext_stats.json
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/ext/build_eval_ext.py
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAG = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "llm"))
sys.stdout.reconfigure(encoding="utf-8")

import anthropic
from sklearn.feature_extraction.text import TfidfVectorizer
import numpy as np

import llm_hdr as L  # api_key()만 쓴다. 모델 이름은 아래 MODEL로 고정한다.

MODEL = "claude-haiku-5-5"
TOPK = 60
CHUNKS = RAG / "contest_rag_v2/rerank/v3/chunks_v3.jsonl"
TEMPLATE = RAG / "submission_template.json"

SYSTEM = ("너는 보험 약관에서 질문의 근거 문장을 찾는 심사관이다. 주어진 passage 중에서 질문에 직접 답하는 문장 하나를 골라, "
          "passage 원문에서 글자 그대로 복사한다. 질문이 특정 특약을 말하면 그 특약의 passage만 고른다. "
          "답이 어떤 passage에도 없으면 passage는 0, evidence는 빈 문자열로 준다. "
          "답은 JSON 한 개만 출력한다: {\"passage\": 번호, \"evidence\": \"원문 문장\"}")


def norm(t):
    return re.sub(r"\s+", "", t)


def main():
    chunks = [json.loads(l) for l in CHUNKS.open(encoding="utf-8")]
    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))["results"]
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 3), sublinear_tf=True)
    X = vec.fit_transform([c["text"] for c in chunks])
    Q = vec.transform([q["question"] for q in template])
    sims = (Q @ X.T).toarray()
    client = anthropic.Anthropic(api_key=L.api_key())

    def ask(i):
        q = template[i]
        top = list(np.argsort(-sims[i])[:TOPK])
        body = "\n\n".join(f"[{n + 1}] [특약: {chunks[c].get('special') or '없음'}]\n{chunks[c]['text']}"
                           for n, c in enumerate(top))
        msg = client.messages.create(model=MODEL, max_tokens=2000, system=SYSTEM,
                                     messages=[{"role": "user", "content": f"질문: {q['question']}\n\nPassage:\n{body}"}])
        text = next((b.text for b in msg.content if b.type == "text"), "")
        m = re.search(r"\{.*\}", text, re.S)
        try:
            obj = json.loads(m.group(0)) if m else {}
            n = int(obj.get("passage", 0))
            ev = str(obj.get("evidence", "")).strip()
        except (json.JSONDecodeError, TypeError, ValueError):
            n, ev = 0, ""
        if not (1 <= n <= len(top)) or not ev:
            return {"id": q["id"], "question": q["question"], "evidence": "", "special": "", "passage_text": "",
                    "chunk_id": "", "verified": False}
        c = chunks[top[n - 1]]
        ok = norm(ev) in norm(c["text"]) and len(norm(ev)) >= 10
        return {"id": q["id"], "question": q["question"], "evidence": ev, "special": c.get("special", ""),
                "passage_text": c["text"], "chunk_id": c["chunk_id"], "verified": ok}

    with ThreadPoolExecutor(max_workers=4) as ex:
        rows = list(ex.map(ask, range(len(template))))
    (HERE / "ext_eval.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    v = sum(r["verified"] for r in rows)
    stats = {"total": len(rows), "verified": v, "no_evidence_or_unverbatim": len(rows) - v, "model": MODEL, "candidates": "char_wb 2-3gram TF-IDF top60"}
    (HERE / "ext_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(stats, flush=True)


if __name__ == "__main__":
    main()
