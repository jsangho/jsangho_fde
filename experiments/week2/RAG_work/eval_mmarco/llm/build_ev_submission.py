"""근거 인용 판정 점수(raw_ev_template.json)로 제출 파일 만들기 (API 없음).
정렬은 llm_hdr_pointwise.main과 같다: 상위 10개를 점수순(같으면 합치기 순서), 나머지는 기존 순서.
산출: ../rw_ev_template.json (제출 형식)
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/llm/build_ev_submission.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
import llm_hdr_pool40 as P
import llm_hdr_posmerge as M
import llm_hdr_pointwise as PW

CAND = 10
rows = json.loads((EVAL.parent / "submission_template.json").read_text(encoding="utf-8"))["results"]
posraw = json.loads((HERE / "raw_posmerge_template.json").read_text(encoding="utf-8"))
ev = json.loads((HERE / "raw_ev_template.json").read_text(encoding="utf-8"))
results = []
empty = 0
for r in rows:
    qid = r["id"]
    cands = M.merge(posraw[qid]["fwd"], posraw[qid]["rev"])
    top = cands[:CAND]
    scores = {c: float(v) for c, v in ev[qid]["scores"].items()}
    empty += not scores
    pos = {c: i for i, c in enumerate(cands)}
    ordered = sorted(top, key=lambda c: (-scores.get(c, 0), pos[c]))
    rest = [c for c in cands if c not in top]
    info = P.cache30[qid]
    rest += sorted([c for c in P.rrf_pool30(qid) if c not in cands], key=lambda c: -info[c]["mm"])
    results.append({"id": qid, "question": r["question"], "contexts": PW.build(ordered + rest)[:5]})
out = EVAL / "rw_ev_template.json"
out.write_text(json.dumps({"results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
print("written", out, len(results), "점수 없음:", empty)
