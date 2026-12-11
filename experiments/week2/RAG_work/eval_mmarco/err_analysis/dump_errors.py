"""오답 분석 덤프 (API 없음). 제출 파일 하나의 로컬 gold 1위 오답과 대회 낮은 점수 문항을 텍스트로 쓴다.
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/err_analysis/dump_errors.py <제출파일> <출력 md>
"""
import json, re, sys, unicodedata
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path.insert(0, str(EVAL))
import score as S  # norm, bigrams, special_core, load_text_specials

import os
gold = [json.loads(l) for l in Path(os.environ.get("GOLD", EVAL / "gold_combined.jsonl")).open(encoding="utf-8")]
gold = [g for g in gold if g["verified"]]
tsp = S.load_text_specials()
specials = {S.special_core(s) for s in set(tsp.values()) if s}

def is_hit(g, passage):
    pb = S.bigrams(passage); gb = S.bigrams(g["evidence"]); total = sum(gb.values())
    if not total or sum((gb & pb).values()) / total < 0.7:
        return False
    named = [s for s in specials if s and s in S.norm(g["question"])]
    if named and g["special"]:
        return tsp.get(passage, "") == g["special"]
    return True

sub = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["results"]
by = {r["id"]: r for r in sub}
out = [f"# 오답 분석: {Path(sys.argv[1]).name}\n"]
fails = []
for g in gold:
    ctx = by[g["id"]]["contexts"][:5]
    rank = next((i + 1 for i, c in enumerate(ctx) if is_hit(g, c)), None)
    if rank != 1:
        fails.append((g, rank, ctx))
out.append(f"1위 아닌 문항 {len(fails)}/{len(gold)}\n")
for g, rank, ctx in fails:
    out.append(f"## {g['id']} (정답 순위: {rank or '없음'}) special={g['special'] or '-'} hard={g.get('hard')}")
    out.append(f"- 질문: {g['question']}")
    out.append(f"- 정답 근거: {g['evidence'][:200]}")
    out.append(f"- 1위 passage: {ctx[0][:200].replace(chr(10),' ')}")
    if rank and rank > 1:
        out.append(f"- 정답 passage: {ctx[rank-1][:200].replace(chr(10),' ')}")
    out.append("")
Path(sys.argv[2]).write_text("\n".join(out), encoding="utf-8")
print(len(fails), "written", sys.argv[2])
