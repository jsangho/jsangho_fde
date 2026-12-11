"""상위 3개 직접 비교 (API 호출 있음, gold_combined 216문항).
- 상위 3개 점수가 모두 같은 질문만 대상.
- 3개 쌍(1-2, 1-3, 2-3)을 앞뒤 순서 바꿔 비교. 두 번 모두 같은 쪽이 이기면 그 쪽이 한 번씩 이긴 것으로 센다(총 점수).
- 점수가 가장 높은 문단을 1위로, 나머지는 기존 순서 유지.
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/top3_pairwise_eval.py
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
import pairwise_eval as P
import lex_tiebreak_eval as E


def run(g):
    rec = E.raw.get(g["id"])
    if not rec:
        return g, None, 0
    sc = {c: float(v) for c, v in rec["scores"].items() if c in E.chunks}
    cands = list(sc)
    pos = {c: i for i, c in enumerate(cands)}
    order = sorted(cands, key=lambda c: (-sc[c], pos[c]))
    top = order[:3]
    if len(top) < 3 or not (sc[top[0]] == sc[top[1]] == sc[top[2]]):
        return g, order, 0
    wins = {c: 0 for c in top}
    calls = 0
    for i in range(3):
        for j in range(i + 1, 3):
            a, b = top[i], top[j]
            w1 = P.ask(g["question"], a, b)
            w2 = P.ask(g["question"], b, a)
            calls += 2
            if w1 == w2 and w1 in wins:
                wins[w1] += 1
    best = sorted(top, key=lambda c: (-wins[c], top.index(c)))
    return g, best + order[3:], calls


def metrics(pairs):
    mrr = h1 = h5 = n = 0
    for g, order in pairs:
        top = order[:5]
        rank = next((i + 1 for i, c in enumerate(top) if E.hit(g, c)), None)
        n += 1
        if rank:
            mrr += 1 / rank
            h5 += 1
            h1 += rank == 1
    return n, mrr / n, h1 / n, h5 / n


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=4) as ex:
        outs = list(ex.map(run, E.gold))
    base, new = [], []
    calls = changed = 0
    for g, order, c in outs:
        if order is None:
            continue
        calls += c
        sc = {x: float(v) for x, v in E.raw[g["id"]]["scores"].items() if x in E.chunks}
        pos = {x: i for i, x in enumerate(sc)}
        b = sorted(sc, key=lambda x: (-sc[x], pos[x]))
        base.append((g, b))
        new.append((g, order))
        changed += order[:1] != b[:1]
    n, m, a, h = metrics(base)
    print(f"base: n={n} MRR@5={m:.4f} Hit@1={a:.4f} Hit@5={h:.4f}")
    n, m, a, h = metrics(new)
    print(f"top3 pairwise: n={n} MRR@5={m:.4f} Hit@1={a:.4f} Hit@5={h:.4f}")
    print(f"API calls={calls}, top-1 changed={changed}")
