"""대회 채점 기준으로 제출 파일을 채점한다(로컬 평가셋 gold.jsonl 사용).

- passage가 정답 근거(gold evidence)의 글자 2-gram 중 70% 이상(중복 개수 반영)을 담으면 hit.
- 질문이 특약명을 말하면 같은 특약의 passage만 hit로 인정한다(특약은 passage 원문으로 찾는다).
- 지표: MRR@5, Hit@1, Hit@5.
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/score.py <제출파일> [...]
"""
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
RAG = ROOT / "experiments/week2/RAG_work"
THRESH = 0.7


def norm(t: str) -> str:
    return re.sub(r"[\s\W_]+", "", unicodedata.normalize("NFKC", t)).lower()


def bigrams(t: str) -> Counter:
    n = norm(t)
    return Counter(n[i:i + 2] for i in range(len(n) - 1))


def special_core(name: str) -> str:
    return norm(name.split("(")[0])


def load_text_specials() -> dict[str, str]:
    m = {}
    for f in [RAG / "contest_rag_v2/chunks_v2.jsonl", RAG / "contest_rag_v2/rerank/v3/chunks_v3.jsonl"]:
        for line in f.open(encoding="utf-8"):
            r = json.loads(line)
            m[r["text"]] = r.get("special", "")
    return m


def main() -> None:
    import os
    gold_path = Path(os.environ.get("GOLD", HERE / "gold.jsonl"))
    gold = [json.loads(l) for l in gold_path.open(encoding="utf-8")]
    gold = [g for g in gold if g["verified"]]
    text_special = load_text_specials()
    specials = {special_core(s) for s in set(text_special.values()) if s}
    gold_bi = {g["id"]: bigrams(g["evidence"]) for g in gold}

    def is_hit(g, passage: str) -> bool:
        pb = bigrams(passage)
        gb = gold_bi[g["id"]]
        total = sum(gb.values())
        cov = sum((gb & pb).values()) / total if total else 0
        if cov < THRESH:
            return False
        named = [s for s in specials if s and s in norm(g["question"])]
        if named and g["special"]:
            return text_special.get(passage, "") == g["special"]
        return True

    only_hard = os.environ.get("HARD") == "1"
    if only_hard:
        gold = [g for g in gold if g.get("hard")]
    print(f"gold={gold_path.name} n={len(gold)} hard_only={only_hard}")
    for path in sys.argv[1:]:
        sub = json.loads(Path(path).read_text(encoding="utf-8"))["results"]
        by_id = {r["id"]: r["contexts"] for r in sub}
        rr = h1 = h5 = 0.0
        for g in gold:
            ctxs = by_id.get(g["id"], [])[:5]
            rank = next((i + 1 for i, c in enumerate(ctxs) if is_hit(g, c)), None)
            if rank:
                rr += 1 / rank
                h5 += 1
                h1 += rank == 1
        n = len(gold)
        print(f"{Path(path).parent.name}/{Path(path).name}: n={n} MRR@5={rr / n:.4f} Hit@1={h1 / n:.4f} Hit@5={h5 / n:.4f}")


if __name__ == "__main__":
    main()
