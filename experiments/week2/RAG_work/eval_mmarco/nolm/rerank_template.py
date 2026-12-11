"""API 없이 하는 제출 파일 만들기: 대회 템플릿 250문항을 dragonkue 리랭커 순서로 정렬한다.

- 후보: finetune_rerank.cands(질문) = RRF 상위 20 (sweep_rerankers.py와 같은 후보 생성).
- 점수: dragonkue/bge-reranker-v2-m3-ko 점수만 쓴다 (sweep에서 w=0, 리랭커만 쓴 설정. gold216 Hit@1 0.8519).
- 출력: nolm/submission_dk_rerank.json (문항당 상위 5개 passage). 형식은 ptw_template.json과 같다.

실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/nolm/rerank_template.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(EVAL / "llm"))
sys.stdout.reconfigure(encoding="utf-8")

import finetune_rerank as F
from sentence_transformers import CrossEncoder

MODEL = "dragonkue/bge-reranker-v2-m3-ko"
TOP = 5
TEMPLATE = EVAL / "llm" / "hdr30_template.json"  # 대회 템플릿 (250문항, id·question)

tpl = json.loads(TEMPLATE.read_text(encoding="utf-8"))
items = tpl["results"] if isinstance(tpl, dict) and "results" in tpl else tpl
import torch
model = CrossEncoder(MODEL, device="cuda", max_length=512, model_kwargs={"torch_dtype": torch.float16})

results = []
for i, it in enumerate(items, 1):
    q = it["question"]
    pool = F.cands(q)[:20]
    s = model.predict([(q, F.text_of(c)) for c in pool], batch_size=10, show_progress_bar=False)
    order = [pool[j] for j in sorted(range(len(pool)), key=lambda j: -float(s[j]))]
    contexts = [F.text_of(c) for c in order[:TOP]]
    results.append({"id": it["id"], "question": q, "contexts": contexts})
    if i % 25 == 0:
        print(i, "/", len(items), flush=True)

out = HERE / "submission_dk_rerank.json"
out.write_text(json.dumps({"results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
print("저장", out, "문항", len(results), "문항당 passage", {len(r["contexts"]) for r in results}, flush=True)
