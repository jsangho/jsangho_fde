"""리랭커 실험 (API 없음): 점수 방식 ptw의 상위 10 후보를 bge-reranker-v2-m3-ko로 다시 채점하고, Haiku 점수와 합친다.

후보 = raw_ptw_gold_combined.json의 10개(Haiku 0~3점 채점 대상). 정답 라벨 = gold_combined.jsonl (216문항, 로컬).
- mode score: bge 점수를 계산해 rerank_exp/bge_ko_gold.json에 캐시한다(없는 문항만 계산).
- mode eval : 가중치별 제출 형식 파일을 만들고 score.py로 채점한다.
    최종 = Haiku(0~3)/3 + w * sigmoid(bge). w=0은 ptw와 같다. w가 아주 크면 bge 순서다.
실행:
  venv/bin/python experiments/week2/RAG_work/eval_mmarco/rerank_exp/bge_ptw.py score
  venv/bin/python experiments/week2/RAG_work/eval_mmarco/rerank_exp/bge_ptw.py eval
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path.insert(0, str(EVAL / "llm"))
sys.stdout.reconfigure(encoding="utf-8")

import llm_hdr as L  # chunks 로드 (API 호출 없음)

MODEL = "dragonkue/bge-reranker-v2-m3-ko"
CACHE = HERE / "bge_ko_gold.json"
GOLD = EVAL / "gold_combined.jsonl"
RAW = EVAL / "llm/raw_ptw_gold_combined.json"
WEIGHTS = [0, 0.25, 0.5, 1, 2, 4, 1000]


def header(c):
    return " ".join(x for x in [c.get("special"), c.get("clause")] if x)


def candidates(raw, qid):
    # raw_ptw의 scores 키 순서가 posmerge 합치기 순서다 (동점 기준으로 사용)
    return list(raw[qid]["scores"].keys())


def do_score(qids, raw, qtext):
    from sentence_transformers import CrossEncoder
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    todo = [q for q in qids if q not in cache]
    print(f"캐시 {len(cache)}, 계산할 문항 {len(todo)}", flush=True)
    if not todo:
        return cache
    model = CrossEncoder(MODEL, device="cpu", max_length=512)
    for i, q in enumerate(todo, 1):
        cands = candidates(raw, q)
        pairs = [(qtext[q], header(L.chunks[c]) + "\n" + L.chunks[c]["text"]) for c in cands]
        s = model.predict(pairs, batch_size=10, show_progress_bar=False)
        cache[q] = {c: float(v) for c, v in zip(cands, s)}
        if i % 20 == 0 or i == len(todo):
            CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            print(f"{i}/{len(todo)}", flush=True)
    CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    return cache


def build(order):
    picked, texts = [], set()
    for c in order:
        t = L.chunks[c]["text"]
        if t in texts:
            continue
        texts.add(t)
        picked.append(t)
        if len(picked) == 5:
            break
    return picked


def do_eval(qids, raw, qtext, bge):
    import subprocess
    outs = []
    for w in WEIGHTS:
        rows = []
        for q in qids:
            cands = candidates(raw, q)
            hs = raw[q]["scores"]
            key = {}
            for c in cands:
                h = float(hs.get(c, 0)) / 3
                b = 1 / (1 + math.exp(-bge[q][c]))
                key[c] = (h + w * b) if w < 1000 else b
            order = sorted(cands, key=lambda c: -key[c])  # 같은 값이면 posmerge 순서 유지(sorted는 안정 정렬)
            rows.append({"id": q, "question": qtext[q], "contexts": build(order)})
        p = HERE / f"sub_w{str(w).replace('.', '_')}.json"
        p.write_text(json.dumps({"results": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
        outs.append(str(p))
    subprocess.run([sys.executable, str(EVAL / "score.py"), *outs],
                   env={**__import__("os").environ, "GOLD": str(GOLD)}, check=True)


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "score"
    gold = [json.loads(l) for l in GOLD.open(encoding="utf-8")]
    qtext = {g["id"]: g["question"] for g in gold}
    raw = json.loads(RAW.read_text(encoding="utf-8"))
    qids = [g["id"] for g in gold]
    if mode == "score":
        do_score(qids, raw, qtext)
    else:
        bge = json.loads(CACHE.read_text(encoding="utf-8"))
        missing = [q for q in qids if q not in bge]
        assert not missing, f"bge 점수 없음: {len(missing)}"
        do_eval(qids, raw, qtext, bge)


if __name__ == "__main__":
    main()
