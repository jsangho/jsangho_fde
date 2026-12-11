"""머리말 버전의 Haiku 순위와 mmarco 점수를 가중치 w로 섞은 제출 파일을 여러 개 만든다.

최종 점수 = w × mmarco(후보 안에서 0~1로 맞춤) + (1 − w) × Haiku(순위를 RRF 식 점수로, 최댓값으로 나눔)
Haiku 순위에 없는 후보는 Haiku 점수 0으로 둔다.
산출: blend_w{w}.json (제출 형식)
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/blend/make_blend.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
RAG = EVAL.parent
sys.path.insert(0, str(EVAL / "llm"))
sys.stdout.reconfigure(encoding="utf-8")
import llm_hdr as L  # 후보 풀(rrf_pool)과 chunks, cache를 그대로 쓴다. 모듈 로드만으로는 API를 부르지 않는다.

raw = json.loads((EVAL / "llm/raw_hdr_all.json").read_text(encoding="utf-8"))
template = json.loads((RAG / "submission_template.json").read_text(encoding="utf-8"))["results"]
WS = [0.0, 0.25, 0.5, 0.75, 1.0]

for w in WS:
    out = []
    for q in template:
        qid = q["id"]
        pool = L.rrf_pool(qid)
        rk = raw[qid]["ranking"]
        hs = {}
        for pos, n in enumerate(rk):
            try:
                i = int(n) - 1
            except (TypeError, ValueError):
                continue
            if 0 <= i < len(pool) and pool[i] not in hs:
                hs[pool[i]] = 1 / (60 + pos + 1)
        hmax = max(hs.values()) if hs else 1
        mm = {c: L.cache[qid][c]["mm"] for c in pool}
        lo, hi = min(mm.values()), max(mm.values())
        span = (hi - lo) or 1
        final = sorted(pool, key=lambda c: -(w * (mm[c] - lo) / span + (1 - w) * hs.get(c, 0) / hmax))
        picked, texts = [], set()
        for c in final:
            t = L.chunks[c]["text"]
            if t in texts:
                continue
            texts.add(t)
            picked.append(t)
            if len(picked) == 5:
                break
        out.append({"id": qid, "question": q["question"], "contexts": picked})
    name = f"blend_w{int(w * 100):03d}.json"
    (HERE / name).write_text(json.dumps({"results": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("만듦", name, flush=True)
