"""API 없이 하는 실험: gold216에서 Haiku 0~3점(ptw)과 dragonkue 리랭커 점수를 섞는다.

- 후보: posmerge 상위 10 (ptw 점수가 있는 후보와 같다). 점수는 raw_ptw_gold_combined.json의 Haiku 점수.
- 리랭커: dragonkue/bge-reranker-v2-m3-ko, GPU fp16. 후보 10개에 대해 점수를 새로 계산한다.
- 결합: 문항 안에서 z 점수로 맞춘 뒤 total = z(Haiku) + w × z(리랭커). w=0은 Haiku만, w=큰 값은 리랭커만.
- 지표: finetune_rerank.eval_order (MRR@5 / Hit@1 / Hit@5, gold216).
- 주의: rw 파이프라인(TF-IDF·재작성 후보)은 gold216에서 Haiku 점수가 없어 여기서 재현하지 않는다. ptw가 rw의 대용이다.

실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/nolm/blend_ptw_dk.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(EVAL / "llm"))
sys.stdout.reconfigure(encoding="utf-8")

import finetune_rerank as F
import llm_hdr_posmerge as M
from sentence_transformers import CrossEncoder

MODEL = "dragonkue/bge-reranker-v2-m3-ko"
CAND = 10
WS = [0.0, 0.25, 0.5, 1.0, 2.0, 1e6]  # 1e6 = 리랭커만 사용

posraw = json.loads((EVAL / "llm/raw_posmerge_gold_combined.json").read_text(encoding="utf-8"))
haiku = json.loads((EVAL / "llm/raw_ptw_gold_combined.json").read_text(encoding="utf-8"))
model = CrossEncoder(MODEL, device="cuda", max_length=512, model_kwargs={"torch_dtype": torch.float16})


def z(x):
    x = np.asarray(x, dtype=float)
    sd = x.std()
    return (x - x.mean()) / (sd if sd > 0 else 1.0)


pools, hs, dk = {}, {}, {}
for g in F.gold216:
    pool = M.merge(posraw[g["id"]]["fwd"], posraw[g["id"]]["rev"])[:CAND]
    pools[g["id"]] = pool
    hs[g["id"]] = [float(haiku[g["id"]]["scores"].get(c, 0)) for c in pool]
    s = model.predict([(g["question"], F.text_of(c)) for c in pool], batch_size=10, show_progress_bar=False)
    dk[g["id"]] = [float(x) for x in s]

report = {}
for w in WS:
    order = {}
    for g in F.gold216:
        pool = pools[g["id"]]
        total = z(hs[g["id"]]) + (w * z(dk[g["id"]]) if w < 1e5 else z(dk[g["id"]]))
        order[g["id"]] = [pool[i] for i in np.argsort(-total, kind="stable")]
    report[f"w{w}"] = F.eval_order(F.gold216, order)
    print(f"w={w}", report[f"w{w}"], flush=True)

(HERE / "blend_ptw_dk_results.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
