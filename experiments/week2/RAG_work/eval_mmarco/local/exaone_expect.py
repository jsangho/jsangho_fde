"""[실험] 로컬 EXAONE-3.5-7.8B-Instruct (4비트)로 후보를 하나씩 채점하고, 점수는 확률 기댓값으로 낸다. API 없음.

- 후보: posmerge 상위 10 (RRF식 합치기). 후보마다 호출 1회, 0~3 중 한 숫자의 다음 토큰 확률을 읽는다.
- 입력을 줄이려고 passage는 800자까지만 쓴다.
- 안전장치: GPU 메모리 점유가 95%를 넘으면 그 자리에서 중단하고, 지금까지 결과를 저장한다.
- 지표: 정답 근거 문장(앞 40자)이 상위 1개에 있는지 (Hit@1). RRF 순서와 비교. 기준은 Haiku 판정 Hit@1 0.9259(ptw).

실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/local/exaone_expect.py [--limit N]
결과: exaone_expect_{limit}.json (중단돼도 그때까지 저장)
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

MODEL_ID = "LGAI-EXAONE/EXAONE-3.5-7.8B-Instruct"
limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 30
CAND = 10
PASSAGE_MAX = 800
MEM_LIMIT = 0.95
golds = F.gold216[:limit]

RUBRIC = PW.SYSTEM.split("답은 JSON")[0].strip()
SYSTEM_ONE = RUBRIC + " 답은 0, 1, 2, 3 중 숫자 하나만 출력한다."

posraw = json.loads((LLM / "raw_posmerge_gold_combined.json").read_text(encoding="utf-8"))
norm = lambda s: re.sub(r"\s+", "", s)
TOTAL_VRAM = torch.cuda.get_device_properties(0).total_memory


def vram_ratio():
    return torch.cuda.memory_reserved() / TOTAL_VRAM


t0 = time.time()
tok = AutoTokenizer.from_pretrained(MODEL_ID, trust_remote_code=True)
model = AutoModelForCausalLM.from_pretrained(
    MODEL_ID,
    quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                           bnb_4bit_compute_dtype=torch.float16),
    device_map="cuda:0", low_cpu_mem_usage=True, trust_remote_code=True,
)
model.eval()
DIGIT_IDS = [tok.convert_tokens_to_ids(str(d)) for d in range(4)]
assert all(i is not None and i != tok.unk_token_id for i in DIGIT_IDS), f"숫자 토큰 확인 필요: {DIGIT_IDS}"
print(f"모델 로드 {time.time() - t0:.1f}s, 숫자 토큰 {DIGIT_IDS}, VRAM 점유 {vram_ratio():.0%}", flush=True)


def expect_score(question, cid):
    c = L.chunks[cid]
    text = c["text"][:PASSAGE_MAX]
    user = (f"질문: {question}\n\n[특약: {c.get('special') or '없음'} / 조항: {c.get('clause') or '없음'}]\n"
            f"{text}\n\n이 passage의 점수(0~3)만 답하라.")
    msgs = [{"role": "system", "content": SYSTEM_ONE}, {"role": "user", "content": user}]
    prompt = tok.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False)
    ids = tok(prompt, return_tensors="pt").input_ids.to("cuda:0")
    with torch.no_grad():
        logits = model(ids).logits[0, -1]
    probs = torch.softmax(logits[DIGIT_IDS].float(), dim=0).tolist()
    del logits
    return sum(i * p for i, p in enumerate(probs)), ids.shape[1]


results = []
stopped = None
for g in golds:
    top = M.merge(posraw[g["id"]]["fwd"], posraw[g["id"]]["rev"])[:CAND]
    ev = norm(g["evidence"])[:40]
    hit = [ev in norm(L.chunks[c]["text"]) for c in top]
    t = time.time()
    scored = []
    for rank, cid in enumerate(top):
        if vram_ratio() > MEM_LIMIT:
            stopped = f"{g['id']} 후보 {rank + 1}: GPU 메모리 {vram_ratio():.0%} > {MEM_LIMIT:.0%}, 중단"
            break
        s, n_in = expect_score(g["question"], cid)
        scored.append((s, rank))
    if stopped:
        print("중단:", stopped, flush=True)
        break
    order = sorted(scored, key=lambda x: (-x[0], x[1]))
    row = {"id": g["id"], "sec": round(time.time() - t, 1), "rrf_hit1": hit[0],
           "expect_hit1": hit[order[0][1]], "vram": round(vram_ratio(), 2)}
    results.append(row)
    print(row, flush=True)

n = len(results)
if n:
    print(f"문항 {n}  RRF Hit@1 {sum(r['rrf_hit1'] for r in results)}/{n}  "
          f"EXAONE 기댓값 Hit@1 {sum(r['expect_hit1'] for r in results)}/{n}  "
          f"평균 {sum(r['sec'] for r in results) / n:.1f}s/문항", flush=True)
(HERE / f"exaone_expect_{limit}.json").write_text(
    json.dumps({"stopped": stopped, "results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
