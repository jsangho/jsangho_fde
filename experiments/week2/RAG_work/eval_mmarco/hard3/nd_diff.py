"""근접 중복 제거(0.5)로 정답 적중이 바뀐 문항을 보여 준다 (API 없음)."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path.insert(0, str(EVAL))
import score as S
gold = [json.loads(l) for l in (HERE / "hard_gold.jsonl").open(encoding="utf-8")]
text_special = S.load_text_specials()
specials = {S.special_core(s) for s in set(text_special.values()) if s}
def is_hit(g, p):
    pb = S.bigrams(p); gb = S.bigrams(g["evidence"]); tot = sum(gb.values())
    if not tot or sum((gb & pb).values()) / tot < 0.7: return False
    named = [s for s in specials if s and s in S.norm(g["question"])]
    if named and g["special"]: return text_special.get(p, "") == g["special"]
    return True
a = {r["id"]: r["contexts"] for r in json.loads((HERE / "sub_rwfull.json").read_text(encoding="utf-8"))["results"]}
b = {r["id"]: r["contexts"] for r in json.loads((HERE / "sub_rwfull_nd.json").read_text(encoding="utf-8"))["results"]}
for g in gold:
    ra = next((i + 1 for i, c in enumerate(a[g["id"]][:5]) if is_hit(g, c)), None)
    rb = next((i + 1 for i, c in enumerate(b[g["id"]][:5]) if is_hit(g, c)), None)
    if ra != rb:
        print(f"## {g['id']} 기준 순위={ra} 중복제거 순위={rb}")
        print(f"- 질문: {g['question']}")
        print(f"- 근거: {g['evidence'][:160]}")
        for i, c in enumerate(a[g['id']][:5], 1):
            print(f"  기준 {i}: {c[:110]!r}")
        for i, c in enumerate(b[g['id']][:5], 1):
            print(f"  중복제거 {i}: {c[:110]!r}")
        print()
