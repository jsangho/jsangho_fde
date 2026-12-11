"""대회 제출 후보에 1·2위 직접 비교 적용 (API 호출 있음, 제출 안 함).
- 기준: rw_template.json (최고 제출, 대회 0.9693)
- 1위와 2위의 0~3점 채점이 같은 질문만 Haiku가 두 passage를 비교(앞뒤 순서 바꿔 두 번).
- 두 번 모두 2위를 고르면 1·2위를 맞바꾼다. 엇갈리면 그대로 둔다.
- 산출: rw_pair_template.json
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/rewrite/pairwise_contest.py
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path.insert(0, str(EVAL))
sys.stdout.reconfigure(encoding="utf-8")

import pairwise_eval as P

best = json.loads((HERE / "rw_template.json").read_text(encoding="utf-8"))["results"]
raw = json.loads((HERE / "raw_rw_template.json").read_text(encoding="utf-8"))
text2id = {}
for cid, d in P.chunks.items():
    text2id.setdefault(d["text"], cid)


def process(item):
    qid, q, ctxs = item["id"], item["question"], item["contexts"]
    if len(ctxs) < 2 or qid not in raw:
        return item, 0, False
    a, b = text2id.get(ctxs[0]), text2id.get(ctxs[1])
    sc = {c: float(v) for c, v in raw[qid]["scores"].items()}
    if a is None or b is None or a not in sc or b not in sc or sc[a] != sc[b]:
        return item, 0, False
    w1 = P.ask(q, a, b)
    w2 = P.ask(q, b, a)
    if w1 == b and w2 == b:
        new = [ctxs[1], ctxs[0]] + ctxs[2:]
        return {"id": qid, "question": q, "contexts": new}, 2, True
    return item, 2, False


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=4) as ex:
        outs = list(ex.map(process, best))
    results = [o[0] for o in outs]
    calls = sum(o[1] for o in outs)
    swapped = sum(o[2] for o in outs)
    out = HERE / "rw_pair_template.json"
    out.write_text(json.dumps({"results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"written {out}, API calls={calls}, swapped={swapped}")
