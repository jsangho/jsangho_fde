import json, time, sys
import torch
sys.stdout.reconfigure(encoding="utf-8")
import contest_rag_v2 as V

tmpl = json.loads(V.TEMPLATE.read_text(encoding="utf-8"))["results"][:10]
_, _, _, meta = V.indexes()
groups = []
for q in tmpl:
    fused = V.rrf([V.vector_top(q["question"], 20), V.bm25_top(q["question"], 20)])[:20]
    groups.append((q["question"], [c for c, _ in fused]))
pairs = [(qq, V.header(meta[c]) + "\n" + meta[c]["text"]) for qq, cs in groups for c in cs]
print("쌍 수", len(pairs), flush=True)

def run(model, mode):
    t = time.perf_counter()
    if mode == "per_question":
        scores = []
        for i in range(0, len(pairs), 20):
            scores += list(model.predict(pairs[i:i+20], batch_size=20, show_progress_bar=False))
    else:
        scores = list(model.predict(pairs, batch_size=mode, show_progress_bar=False))
    return time.perf_counter() - t, scores

def top5(scores):
    out = []
    for g in range(10):
        s = scores[g*20:(g+1)*20]
        order = sorted(range(20), key=lambda i: -float(s[i]))[:5]
        out.append([groups[g][1][i] for i in order])
    return out

m = V.reranker()
m.predict(pairs[:4], batch_size=4, show_progress_bar=False)  # 워밍업
t0, s0 = run(m, "per_question")
print(f"A 질문별 배치20: {t0:.1f}s", flush=True)
t1, s1 = run(m, 64)
print(f"B 전체 배치64: {t1:.1f}s", flush=True)
ref = top5(s0)
print("B 순서 일치", top5(s1) == ref, flush=True)

from sentence_transformers import CrossEncoder
qm = CrossEncoder(V.RERANKER, device="cpu", max_length=1024)
qm.model = torch.quantization.quantize_dynamic(qm.model, {torch.nn.Linear}, dtype=torch.qint8)
qm.predict(pairs[:4], batch_size=4, show_progress_bar=False)
t2, s2 = run(qm, 64)
print(f"C int8 + 배치64: {t2:.1f}s", flush=True)
q5 = top5(s2)
same = sum(1 for a, b in zip(q5, ref) if a == b)
print(f"C Top-5 순서 일치 질문: {same}/10", flush=True)
