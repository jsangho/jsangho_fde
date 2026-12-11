"""[실험] 로컬 Qwen2.5-3B-Instruct (4비트, bitsandbytes, GPU)로 판정 시간과 메모리를 잰다. API 없음.

- 같은 후보(posmerge 상위 10), 같은 프롬프트(llm_hdr_pointwise.SYSTEM)로 0~3점을 매긴다.
- 기본은 문항 3개 (시간·메모리 확인). --limit N으로 늘린다.
- 결과: 문항별 시간, GPU 메모리, 점수, Haiku 점수와 일치율.

실행: venv/bin/python experiments/week2/RAG_work/eval_mmarco/local/qwen_ptw_test.py [--limit N]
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
CAND = 10

limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 3
golds = F.gold216[:limit]

posraw = json.loads((LLM / "raw_posmerge_gold_combined.json").read_text(encoding="utf-8"))
haiku = json.loads((LLM / "raw_ptw_gold_combined.json").read_text(encoding="utf-8"))

t0 = time.time()
tok = AutoTokenizer.from_pretrained(MODEL_ID, trust_remote_code=True)
model = AutoModelForCausalLM.from_pretrained(trust_remote_code=True, pretrained_model_name_or_path=
    MODEL_ID,
    quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                           bnb_4bit_compute_dtype=torch.float16),
    device_map="cuda:0",
)
model.eval()
print(f"모델 로드 {time.time() - t0:.1f}s, GPU 메모리 {torch.cuda.memory_allocated() / 1e9:.2f}GB", flush=True)


def judge(question, order):
    body = "\n\n".join(f"[{i + 1}] [특약: {L.chunks[c].get('special') or '없음'} / 조항: {L.chunks[c].get('clause') or '없음'}]\n{L.chunks[c]['text']}"
                        for i, c in enumerate(order))
    msgs = [{"role": "system", "content": PW.SYSTEM},
            {"role": "user", "content": f"질문: {question}\n\n후보:\n{body}\n\n후보는 1번부터 {len(order)}번까지 모두 있다. 모든 번호의 점수를 빠짐없이 JSON으로 적어라."}]
    prompt = tok.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False)
    ids = tok(prompt, return_tensors="pt").input_ids.to("cuda:0")
    with torch.no_grad():
        out = model.generate(ids, max_new_tokens=300, do_sample=False)
    text = tok.decode(out[0][ids.shape[1]:], skip_special_tokens=True)
    m = re.search(r"\{.*\}", text, re.S)
    scores = {}
    try:
        obj = json.loads(m.group(0))
        raw = obj["scores"] if isinstance(obj, dict) and "scores" in obj else obj
        for k, v in raw.items():
            i = int(k) - 1
            if 0 <= i < len(order):
                scores[order[i]] = float(v)
    except Exception:
        scores = {}
    return scores, text, ids.shape[1]


results = []
for g in golds:
    merged = M.merge(posraw[g["id"]]["fwd"], posraw[g["id"]]["rev"])
    top = merged[:CAND]
    t = time.time()
    scores, text, n_in = judge(g["question"], top)
    dt = time.time() - t
    hs = haiku[g["id"]]["scores"]
    agree = sum(1 for c in top if c in scores and c in hs and scores[c] == hs[c])
    n_ok = sum(1 for c in top if c in scores)
    row = {"id": g["id"], "sec": round(dt, 1), "input_tokens": n_in, "parsed": n_ok, "agree_with_haiku": agree,
           "gpu_peak_GB": round(torch.cuda.max_memory_allocated() / 1e9, 2)}
    results.append(row)
    print(row, flush=True)
    print("raw:", text[:400].replace(chr(10), " "), flush=True)
    if n_ok == 0:
        print("파싱 실패 출력:", text[:300], flush=True)

tot = sum(r["sec"] for r in results)
print(f"평균 {tot / len(results):.1f}s/문항, 예상 216문항 {tot / len(results) * 216 / 60:.0f}분", flush=True)
(HERE / f"qwen_test_{limit}.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
