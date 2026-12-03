"""API 없이 하는 실험: 리랭커(mmarco-mMiniLMv2)를 우리 데이터로 미세 조정한다. 모든 계산은 CPU, API 호출 없음.

- 학습: ext2 150문항 (질문 -> 정답 chunk, chunk_id 라벨). 학습 쌍 = 정답 1개 + 음성 7개(같은 질문의 RRF 상위 후보 중 정답이 아닌 것).
- 평가 (학습에 쓰지 않은 세트): gold216(검증된 문항), hard126. 후보 = RRF 상위 20.
- 비교: (a) RRF 순서, (b) 기본 mmarco 리랭커, (c) 미세 조정 리랭커. 지표는 상위 5 안의 MRR@5 / Hit@1 / Hit@5 (score.py와 같은 적중 규칙).
- 중복 확인: 평가 세트의 정답 chunk 중 학습 chunk와 겹치는 수를 출력한다.

실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/nolm/finetune_rerank.py
산출: nolm/ft_model/ (미세 조정 모델), nolm/results.json
"""
import json
import random
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
RAG = EVAL.parent
V2 = RAG / "contest_rag_v2"
sys.path.insert(0, str(V2))
sys.path.insert(0, str(EVAL / "llm"))
sys.path.insert(0, str(EVAL))
sys.stdout.reconfigure(encoding="utf-8")

import contest_rag_v2 as V
import llm_hdr as L
import score as S
from sentence_transformers import CrossEncoder, InputExample
from torch.utils.data import DataLoader

V.CHUNKS = V2 / "rerank/v3/chunks_v3.jsonl"
V.DB_DIR = V2 / "rerank/v3/chroma_db_v3"
BASE = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
K = 20
NEG = 7
random.seed(2026)


def head(c):
    return " ".join(x for x in [L.chunks[c].get("special"), L.chunks[c].get("clause")] if x)


def text_of(c):
    return head(c) + "\n" + L.chunks[c]["text"]


def rrf(lists, n):
    sc = {}
    for lst in lists:
        for r, c in enumerate(lst, 1):
            sc[c] = sc.get(c, 0) + 1 / (60 + r)
    return sorted(sc, key=lambda c: -sc[c])[:n]


def cands(q):
    return rrf([V.vector_top(q, 40), V.bm25_top(q, 40)], K)


# 학습 데이터
ext2 = [json.loads(l) for l in (EVAL / "ext2/ext2.jsonl").open(encoding="utf-8")]
ext2 = [e for e in ext2 if e.get("verified") and e.get("chunk_id") in L.chunks]
train_pairs = []
for e in ext2:
    pos = e["chunk_id"]
    pool = [c for c in cands(e["question"]) if c != pos]
    negs = random.sample(pool[:15], min(NEG, len(pool[:15])))
    train_pairs.append(InputExample(texts=[e["question"], text_of(pos)], label=1.0))
    for n in negs:
        train_pairs.append(InputExample(texts=[e["question"], text_of(n)], label=0.0))
print("학습 쌍", len(train_pairs), "문항", len(ext2), flush=True)

# 평가 세트
gold216 = [json.loads(l) for l in (EVAL / "gold_combined.jsonl").open(encoding="utf-8") if json.loads(l).get("verified", True)]
hard126 = [json.loads(l) for l in (EVAL / "hard3/hard_gold.jsonl").open(encoding="utf-8")]
text_special = S.load_text_specials()
specials = {S.special_core(s) for s in set(text_special.values()) if s}


def is_hit(g, passage):
    pb = S.bigrams(passage)
    gb = S.bigrams(g["evidence"])
    tot = sum(gb.values())
    if not tot or sum((gb & pb).values()) / tot < 0.7:
        return False
    named = [s for s in specials if s and s in S.norm(g["question"])]
    if named and g.get("special"):
        return text_special.get(passage, "") == g["special"]
    return True


def eval_order(golds, order_of):
    rr = h1 = h5 = 0.0
    for g in golds:
        ctx = [L.chunks[c]["text"] for c in order_of[g["id"]][:5]]
        rank = next((i + 1 for i, t in enumerate(ctx) if is_hit(g, t)), None)
        if rank:
            rr += 1 / rank
            h5 += 1
            h1 += rank == 1
    n = len(golds)
    return {"MRR@5": round(rr / n, 4), "Hit@1": round(h1 / n, 4), "Hit@5": round(h5 / n, 4), "n": n}


def rerank(model, golds, pools):
    out = {}
    for g in golds:
        pool = pools[g["id"]]
        s = model.predict([(g["question"], text_of(c)) for c in pool], batch_size=20, show_progress_bar=False)
        out[g["id"]] = [c for c, _ in sorted(zip(pool, s), key=lambda x: -float(x[1]))]
    return out


if __name__ == "__main__":
    # 평가 후보: 템플릿 기준 RRF 상위 20 (gold216은 캐시에서, hard126은 벡터·BM25에서)
    import llm_hdr_pool40 as P
    pools = {}
    for g in gold216:
        pools[g["id"]] = P.rrf_pool30(g["id"])[:K]
    for g in hard126:
        pools[g["id"]] = cands(g["question"])
    # 학습 세트 제외 확인: 평가 정답 chunk와 학습 chunk 겹침
    train_chunks = {e["chunk_id"] for e in ext2}
    hard_overlap = sum(1 for g in hard126 if g.get("gold_chunk") in train_chunks)
    print("hard 정답 chunk 중 학습과 겹침:", hard_overlap, "/", len(hard126), flush=True)

    results = {}
    rrf_order = {k: v for k, v in pools.items()}
    results["rrf"] = {"gold216": eval_order(gold216, rrf_order), "hard126": eval_order(hard126, rrf_order)}
    print("rrf", results["rrf"], flush=True)

    base = CrossEncoder(BASE, device="cpu", max_length=512)
    b216 = rerank(base, gold216, pools)
    b126 = rerank(base, hard126, pools)
    results["base_mmarco"] = {"gold216": eval_order(gold216, b216), "hard126": eval_order(hard126, b126)}
    print("base", results["base_mmarco"], flush=True)

    # 직접 학습 루프 (sentence-transformers의 fit은 datasets 패키지가 필요해서 쓰지 않는다)
    import torch
    # WSL 메모리 부족으로 학습 중 끊겼다(8GB PC). 그래서 (1) 어휘 임베딩(약 25만 토큰 × 384)은 고정하고
    # (2) 작은 묶음(4)으로 나눠 계산한 뒤 16개 분량을 모아 한 번 갱신한다(기울기 누적). 결과는 같은 16 묶음 학습이다.
    ft = CrossEncoder(BASE, device="cpu", max_length=512)
    torch.manual_seed(2026)
    torch.set_num_threads(4)
    ft.model.base_model.embeddings.word_embeddings.weight.requires_grad_(False)
    opt = torch.optim.AdamW([p for p in ft.model.parameters() if p.requires_grad], lr=2e-5)
    lossf = torch.nn.BCEWithLogitsLoss()
    ft.model.train()
    order = list(range(len(train_pairs)))
    MICRO, ACC = 4, 4
    for epoch in range(1):
        random.shuffle(order)
        for i in range(0, len(order), MICRO * ACC):
            opt.zero_grad()
            group = order[i:i + MICRO * ACC]
            for k in range(0, len(group), MICRO):
                batch = [train_pairs[j] for j in group[k:k + MICRO]]
                enc = ft.tokenizer([b.texts[0] for b in batch], [b.texts[1] for b in batch],
                                   padding=True, truncation=True, max_length=512, return_tensors="pt")
                y = torch.tensor([b.label for b in batch], dtype=torch.float)
                logit = ft.model(**enc).logits.view(-1)
                loss = lossf(logit, y) * len(batch) / len(group)
                loss.backward()
                del enc, logit, loss
            opt.step()
            if (i // (MICRO * ACC)) % 10 == 0:
                print("학습 진행", i, "/", len(order), flush=True)
    ft.model.eval()
    ft.save(str(HERE / "ft_model"))
    f216 = rerank(ft, gold216, pools)
    f126 = rerank(ft, hard126, pools)
    results["finetuned"] = {"gold216": eval_order(gold216, f216), "hard126": eval_order(hard126, f126)}
    print("finetuned", results["finetuned"], flush=True)
    # 학습 chunk와 겹치지 않는 hard 문항만 따로 본다 (학습 누수 확인)
    clean = [g for g in hard126 if g.get("gold_chunk") not in train_chunks]
    results["clean_hard"] = {"n": len(clean),
                             "rrf": eval_order(clean, rrf_order), "base_mmarco": eval_order(clean, b126),
                             "finetuned": eval_order(clean, f126)}
    print("clean_hard", results["clean_hard"], flush=True)
    (HERE / "results.json").write_text(json.dumps({"hard_overlap": hard_overlap, **results}, ensure_ascii=False, indent=1), encoding="utf-8")
