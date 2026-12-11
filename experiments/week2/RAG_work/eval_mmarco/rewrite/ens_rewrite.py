"""0~3점 채점(raw_rw_template)과 0~10점 채점(raw_rw_z10_template)을 합쳐 상위 5개를 고른다. API 호출 없음.
정렬 점수 = s03/3 + s10/10 (둘 다 있는 후보만). 동점이면 s10, 그다음 s03.
산출: rw_ens_template.json (제출 형식)
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/rewrite/ens_rewrite.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
RAG = EVAL.parent
sys.path.insert(0, str(EVAL / "llm"))
sys.stdout.reconfigure(encoding="utf-8")

import llm_hdr_pointwise as PW

a = json.loads((HERE / "raw_rw_template.json").read_text(encoding="utf-8"))
b = json.loads((HERE / "raw_rw_z10_template.json").read_text(encoding="utf-8"))
best = {x["id"]: x["contexts"] for x in json.loads((HERE / "rw_template.json").read_text(encoding="utf-8"))["results"]}
tmpl = json.loads((RAG / "submission_template.json").read_text(encoding="utf-8"))["results"]

results = []
for q in tmpl:
    qid = q["id"]
    sa = {c: float(v) for c, v in a[qid]["scores"].items()}
    sb = {c: float(v) for c, v in b[qid]["scores"].items()}
    both = [c for c in sa if c in sb]
    ranked = sorted(both, key=lambda c: (-(sa[c] / 3 + sb[c] / 10), -sb[c], -sa[c]))
    contexts = PW.build(ranked[:5])
    for c in best[qid]:  # 빈자리는 현재 최고 제출의 passage로 채운다
        if len(contexts) >= 5:
            break
        if c not in contexts:
            contexts.append(c)
    results.append({"id": qid, "question": q["question"], "contexts": contexts[:5]})

out = HERE / "rw_ens_template.json"
out.write_text(json.dumps({"results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
print("written", out, len(results))
