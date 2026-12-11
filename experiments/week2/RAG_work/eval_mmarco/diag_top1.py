"""1위 실패 진단 (API 호출 없음). gold_combined 216문항 기준.
- 후보에 정답이 있었는지(recall), 있었다면 점수 순서에서 몇 위였는지 본다.
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/diag_top1.py
"""
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
import lex_tiebreak_eval as E  # gold, raw, hit(), chunks 로드

pos_counts = Counter()
misses = []
for g in E.gold:
    rec = E.raw.get(g["id"])
    if not rec:
        continue
    sc = {c: float(v) for c, v in rec["scores"].items() if c in E.chunks}
    cands = list(sc)
    pos = {c: i for i, c in enumerate(cands)}
    order = sorted(cands, key=lambda c: (-sc[c], pos[c]))
    hits = [i for i, c in enumerate(order) if E.hit(g, c)]
    if not hits:
        pos_counts["후보에 정답 없음"] += 1
        continue
    first = hits[0] + 1
    if first == 1:
        pos_counts["1위 정답"] += 1
    else:
        pos_counts[f"정답은 {first}위"] += 1
        misses.append((g["id"], first, len(cands)))
for k, v in sorted(pos_counts.items()):
    print(k, v)
print("1위 아닌 질문 수:", len(misses), "예:", misses[:8])
