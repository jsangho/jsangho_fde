"""[실험] 로컬 Qwen2.5-3B (4비트)로 후보를 하나씩 채점하고, 점수는 확률 기댓값으로 낸다. API 없음.

- 후보: posmerge 상위 10 (RRF식 합치기). 후보마다 호출 1회, 0~3 중 한 숫자의 다음 토큰 확률을 읽는다.
- 점수 = 0·p0 + 1·p1 + 2·p2 + 3·p3 (기댓값). 동점은 합치기 순서.
- 지표: 정답 근거 문장(앞 40자)이 상위 1개에 있는지 (Hit@1). RRF 순서와 비교.

실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/local/qwen_expect_test.py [--limit N] [--model ID]
결과: qwen_expect_{limit}.json
"""
import json
import re
import sys
import time
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
LLM = EVAL / "llm"
sys.path.insert(0, str(LLM))
sys.path.insert(0, str(EVAL / "nolm"))
sys.stdout.reconfigure(encoding="utf-8")

import llm_hdr as L
import llm_hdr_posmerge as M
import llm_hdr_pointwise as PW
import finetune_rerank as F

MODEL_ID = sys.argv[sys.argv.index("--model") + 1] if "--model" in sys.argv else "Qwen/Qwen2.5-3B-Instruct"
limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 30
CAND = 10
golds = F.gold216[:limit]

# 루브릭은 PW.SYSTEM과 같고, 출력만 숫자 하나로 바꾼다.
RUBRIC = PW.SYSTEM.split("답은 JSON")[0].strip()
SYSTEM_ONE = RUBRIC + " 답은 0, 1, 2, 3 중 숫자 하나만 출력한다."

posraw = json.loads((LLM / "raw_posmerge_gold_combined.json").read_text(encoding="utf-8"))
norm = lambda s: re.sub(r"\s+", "", s)

t0 = time.time()
tok = AutoTokenizer.from_pretrained(MODEL_ID, trust_remote_code=True)
model = AutoModelForCausalLM.from_pretrained(
    MODEL_ID,
    quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                           bnb_4bit_compute_dtype=torch.float16),
    device_map="cuda:0", low_cpu_mem_usage=True,
)
model.eval()
DIGIT_IDS = [tok.convert_tokens_to_ids(str(d)) for d in range(4)]
print(f"모델 로드 {time.time() - t0:.1f}s, 숫자 토큰 id {DIGIT_IDS}", flush=True)


def expect_score(question, cid):
    c = L.chunks[cid]
    user = (f"질문: {question}\n\n[특약: {c.get('special') or '없음'} / 조항: {c.get('clause') or '없음'}]\n"
            f"{c['text']}\n\n이 passage의 점수(0~3)만 답하라.")
    msgs = [{"role": "system", "content": SYSTEM_ONE}, {"role": "user", "content": user}]
    prompt = tok.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False)
    ids = tok(prompt, return_tensors="pt").input_ids.to("cuda:0")
    with torch.no_grad():
        logits = model(ids).logits[0, -1]
    probs = torch.softmax(logits[DIGIT_IDS].float(), dim=0).tolist()
    return sum(i * p for i, p in enumerate(probs)), probs, ids.shape[1]


results = []
for g in golds:
    top = M.merge(posraw[g["id"]]["fwd"], posraw[g["id"]]["rev"])[:CAND]
    ev = norm(g["evidence"])[:40]
    hit = [ev in norm(L.chunks[c]["text"]) for c in top]
    t = time.time()
    scored = []
    for rank, cid in enumerate(top):
        s, probs, n_in = expect_score(g["question"], cid)
        scored.append((s, rank, cid, probs))
    dt = time.time() - t
    order = sorted(scored, key=lambda x: (-x[0], x[1]))
    new_hit1 = hit[order[0][1]]
    row = {"id": g["id"], "sec": round(dt, 1), "rrf_hit1": hit[0], "expect_hit1": new_hit1,
           "expect_scores": [round(x[0], 2) for x in sorted(scored, key=lambda x: x[1])],
           "gpu_peak_GB": round(torch.cuda.max_memory_allocated() / 1e9, 2)}
    results.append(row)
    print(row, flush=True)

n = len(results)
print(f"문항 {n}  RRF Hit@1 {sum(r['rrf_hit1'] for r in results)}/{n}  "
      f"기댓값 재정렬 Hit@1 {sum(r['expect_hit1'] for r in results)}/{n}  "
      f"평균 {sum(r['sec'] for r in results) / n:.1f}s/문항", flush=True)
(HERE / f"qwen_expect_{limit}.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
