"""E 유형 확인: 1위 실패 문항 중 1위 passage가 정답 근거를 상당히 담고 있는 경우를 찾는다 (API 없음).
기준: 근거 2-gram 중 1위 passage에 있는 비율(커버리지). 70% 미만이면 정답 판정이 안 되지만,
50% 이상이면 라벨과 판정이 애매한 후보로 본다. 실제로 답이 되는지는 읽고 확인해야 한다.
"""
import json, os, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path.insert(0, str(EVAL))
import score as S

def cov(ev, p):
    eb = S.bigrams(ev); pb = S.bigrams(p); tot = sum(eb.values())
    return sum((eb & pb).values()) / tot if tot else 0

sets = {
    "gold216": (EVAL / "rewrite/rw_template.json", EVAL / "gold_combined.jsonl"),
    "hard126": (EVAL / "hard3/sub_rwfull.json", EVAL / "hard3/hard_gold.jsonl"),
}
for name, (subp, goldp) in sets.items():
    gold = {g["id"]: g for g in map(json.loads, Path(goldp).read_text(encoding="utf-8").splitlines()) if g.get("verified", True)}
    sub = {r["id"]: r["contexts"] for r in json.loads(Path(subp).read_text(encoding="utf-8"))["results"]}
    print(f"## {name}")
    for qid, g in gold.items():
        if qid not in sub: continue
        ctx = sub[qid][:5]
        # 정답 판정 (score.py와 같은 70% 기준) 여부 확인 없이, 1위 실패만 본다
        if cov(g["evidence"], ctx[0]) >= 0.7:
            continue  # 1위가 정답
        c_top = cov(g["evidence"], ctx[0])
        c_best = max((cov(g["evidence"], c), i + 1) for i, c in enumerate(ctx))
        if c_best[0] >= 0.5:
            print(f"{qid} 1위커버={c_top:.2f} 최대커버={c_best[0]:.2f}(순위 {c_best[1]}) 질문: {g['question'][:70]}")
