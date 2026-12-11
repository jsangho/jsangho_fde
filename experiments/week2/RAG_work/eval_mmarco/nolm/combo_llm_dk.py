"""API 없이 하는 실험: 캐시된 LLM 점수(0~3점, raw_ptw_gold_combined.json)에 dragonkue 리랭커 점수를 더한다.

- LLM 점수와 후보 목록은 이미 저장된 파일을 그대로 쓴다. 판정 모델은 부르지 않는다.
- dragonkue 리랭커는 캐시된 모델로 후보 점수만 계산한다.
- 결합: total = llm + a * z(dragonkue), z는 질문 안에서 맞춘 값. a=0이면 LLM 순서만 쓴다.
- 평가 세트: gold216만 (hard126에는 LLM 점수 캐시가 없다). a는 gold216을 보고 고르므로 과대평가될 수 있다.

실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/nolm/combo_llm_dk.py
"""
import json
from pathlib import Path

import numpy as np
from sentence_transformers import CrossEncoder

import finetune_rerank as F

HERE = Path(__file__).resolve().parent
LLM_PATH = HERE.parent / "llm" / "raw_ptw_gold_combined.json"
MODEL = "dragonkue/bge-reranker-v2-m3-ko"
ALPHAS = (0.0, 0.25, 0.5, 1.0, 2.0, 4.0)

llm = json.loads(LLM_PATH.read_text(encoding="utf-8"))
golds = [g for g in F.gold216 if g["id"] in llm]
print("LLM 점수 있는 gold 문항:", len(golds), flush=True)


def z(x):
    x = np.asarray(x, dtype=float)
    sd = x.std()
    return (x - x.mean()) / (sd if sd > 0 else 1.0)


# 1) dragonkue 점수 계산 (질문별 후보 = LLM 점수가 있는 후보)
cache_path = HERE / "combo_dk_gold216.json"
if cache_path.exists():
    dk = json.loads(cache_path.read_text(encoding="utf-8"))
else:
    model = CrossEncoder(MODEL, device="cpu", max_length=512)
    dk = {}
    for i, g in enumerate(golds, 1):
        cs = list(llm[g["id"]]["scores"].keys())
        s = model.predict([(g["question"], F.text_of(c)) for c in cs], batch_size=10, show_progress_bar=False)
        dk[g["id"]] = {c: float(v) for c, v in zip(cs, s)}
        if i % 40 == 0:
            print("dk", i, "/", len(golds), flush=True)
    cache_path.write_text(json.dumps(dk), encoding="utf-8")

# 2) 알파별 순위와 평가
report = {}
for a in ALPHAS:
    order = {}
    for g in golds:
        sc = llm[g["id"]]["scores"]
        cs = list(sc.keys())  # 저장된 후보 순서 = 원래 순서 (동점 처리용)
        l = np.array([sc[c] for c in cs], dtype=float)
        d = z([dk[g["id"]][c] for c in cs])
        total = l + a * d  # LLM 점수 원값 + a * 리랭커 z
        idx = sorted(range(len(cs)), key=lambda i: (-total[i], i))
        order[g["id"]] = [cs[i] for i in idx]
    r = F.eval_order(golds, order)
    report[f"a={a}"] = r
    print(f"a={a}", r, flush=True)

(HERE / "combo_llm_dk_results.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
