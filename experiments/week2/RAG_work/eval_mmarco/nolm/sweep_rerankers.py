"""API 없이 하는 실험: 캐시에 있는 리랭커 두 개를 같은 후보(RRF 상위 20)에 붙여 본다.

- 후보와 평가 세트는 finetune_rerank.py와 같다 (gold216, hard126). 기본 mmarco 리랭커 결과는 이미 0.8765 / 0.8657.
- 모델 한 개씩 점수를 계산해 nolm/scores_<이름>.json에 캐시한다. 메모리를 아끼려고 한 번에 한 모델만 올린다.
- 결합 방식: 리랭커 점수를 질문 안에서 z 점수로 맞춘 뒤, RRF 순위 점수(z)를 w만큼 더한다. w=0은 리랭커만 쓴다.
  w는 0, 0.25, 0.5, 1.0 중에서 고른다. 평가 세트를 본 뒤 고른 값이라 과대평가될 수 있다.

실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/nolm/sweep_rerankers.py [모델이름 ...]
"""
import json
import sys
from pathlib import Path

import numpy as np

import finetune_rerank as F  # 후보 생성, 평가 함수, 평가 세트 (학습 코드는 __main__에서만 실행됨)
import llm_hdr_pool40 as P
from sentence_transformers import CrossEncoder

HERE = Path(__file__).resolve().parent
K = 20
MODELS = {
    "dragonkue_ko": "dragonkue/bge-reranker-v2-m3-ko",
    "bge_m3": "BAAI/bge-reranker-v2-m3",
}


def pools_for(golds_a, golds_b):
    pools = {}
    for g in golds_a:
        pools[g["id"]] = P.rrf_pool30(g["id"])[:K]
    for g in golds_b:
        pools[g["id"]] = F.cands(g["question"])
    return pools


def score_all(model, golds, pools, name):
    out = {}
    for g in golds:
        pool = pools[g["id"]]
        s = model.predict([(g["question"], F.text_of(c)) for c in pool], batch_size=10, show_progress_bar=False)
        out[g["id"]] = [float(x) for x in s]
        if len(out) % 40 == 0:
            print(name, len(out), "/", len(golds), flush=True)
    return out


def z(x):
    x = np.asarray(x, dtype=float)
    sd = x.std()
    return (x - x.mean()) / (sd if sd > 0 else 1.0)


def order_with(golds, pools, scores, w):
    order = {}
    for g in golds:
        pool = pools[g["id"]]
        rrf_rank = np.arange(len(pool))  # 후보는 RRF 순서로 들어 있다
        rrf_z = z(1.0 / (60 + rrf_rank + 1))
        total = z(scores[g["id"]]) + w * rrf_z
        order[g["id"]] = [pool[i] for i in np.argsort(-total)]
    return order


def main(names):
    golds_a = F.gold216
    golds_b = F.hard126
    pools = pools_for(golds_a, golds_b)
    all_golds = golds_a + golds_b
    report = {}
    for name in names:
        cache = HERE / f"scores_{name}.json"
        if cache.exists():
            scores = json.loads(cache.read_text(encoding="utf-8"))
        else:
            model = CrossEncoder(MODELS[name], device="cpu", max_length=512)
            scores = score_all(model, all_golds, pools, name)
            cache.write_text(json.dumps(scores), encoding="utf-8")
            del model
        for w in (0.0, 0.25, 0.5, 1.0):
            ord_a = order_with(golds_a, pools, scores, w)
            ord_b = order_with(golds_b, pools, scores, w)
            r = {"gold216": F.eval_order(golds_a, ord_a), "hard126": F.eval_order(golds_b, ord_b)}
            report[f"{name}_w{w}"] = r
            print(name, "w", w, r, flush=True)
    (HERE / "sweep_results.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:] or list(MODELS))
