"""두 제출의 1위 충돌을 Haiku가 양방향으로 판정한다 (두 순서 모두 같은 답일 때만 바꾼다).
기준: rw_template. 충돌 문항: rw_template 1위 != rw_ev_template 1위.
산출: rewrite/rw_adj_template.json (제출 형식), adj_log.json (판정 기록)
실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/adjudicate_top1.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
import pairwise_eval as PE  # chunks, ask(question, first, second)

rw = json.loads((HERE / "rewrite/rw_template.json").read_text(encoding="utf-8"))["results"]
ev = json.loads((HERE / "rw_ev_template.json").read_text(encoding="utf-8"))["results"]
text2id = {v["text"]: k for k, v in PE.chunks.items()}
ev_by = {r["id"]: r for r in ev}
rw_by = {r["id"]: r for r in rw}
out, log = [], []
for r in rw:
    q = r["id"]
    a = text2id.get(r["contexts"][0])
    b = text2id.get(ev_by[q]["contexts"][0])
    if a is None or b is None or a == b:
        out.append(r); continue
    w1 = PE.ask(r["question"], a, b)
    w2 = PE.ask(r["question"], b, a)
    log.append({"id": q, "rw": a, "ev": b, "w1": w1, "w2": w2})
    if w1 is not None and w1 == w2 and w1 == b:
        ctx = [PE.chunks[b]["text"]] + [t for t in r["contexts"] if t != PE.chunks[b]["text"]]
        out.append({"id": q, "question": r["question"], "contexts": ctx[:5]})
    else:
        out.append(r)
flipped = sum(1 for l in log if l["w1"] == l["w2"] == l["ev"])
(HERE / "rewrite/rw_adj_template.json").write_text(json.dumps({"results": out}, ensure_ascii=False, indent=1), encoding="utf-8")
(HERE / "adj_log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
print("conflicts", len(log), "flipped to ev-top1", flipped)
