"""3강 실습 01: Llama 3.2 3B(4bit) + KULLM-v2 LoRA 파인튜닝. 강의 노트북(01. llama-3.2-3b-kullm-finetuning.ipynb)을 스크립트로.

Colab 대신 이 PC GPU(RTX 3050 6GB). 설정은 노트북 그대로(r=32, 어텐션 4개, 5,000건, 300 step, 배치 2×누적 4, lr 2e-4).
바꾼 점: 표본 seed 고정(3407), 전·후 비교는 같은 질문을 탐욕 디코딩으로(무작위 없이 비교), loss를 파일·그래프로 남김.
실행: .venv/bin/python finetune.py   (결과: run.log, outputs/loss.csv, loss.png, before_after.md, 어댑터 model/)
"""
import csv
import json
import time
from pathlib import Path

from unsloth import FastLanguageModel, is_bfloat16_supported  # unsloth를 먼저 import (패치)
from unsloth.chat_templates import get_chat_template
import torch
from datasets import load_dataset
from transformers import TrainerCallback
from trl import SFTConfig, SFTTrainer

HERE = Path(__file__).parent
OUT = HERE / "outputs"
OUT.mkdir(exist_ok=True)
QUESTIONS = [
    "안녕? 너 이름은 뭐니? 자기소개를 해줄래?",
    "피보나치 수열을 계속 이어서 써줄래?: 1, 1, 2, 3, 5, 8,",
    "김치찌개 끓이는 방법을 세 단계로 알려줘.",
    "다음 문장을 영어로 번역해줘: 오늘은 비가 와서 집에 있었다.",
]
ALPACA = """Below is an instruction that describes a task, paired with an input that provides further context. Write a response that appropriately completes the request.

### Instruction:
{}

### Input:
{}

### Response:
{}"""


def answer(model, tokenizer, q, chat=True):
    """chat=True: 노트북처럼 llama-3.1 대화 형식. False: 학습에 쓴 Alpaca 형식."""
    FastLanguageModel.for_inference(model)
    if chat:
        inputs = tokenizer.apply_chat_template([{"role": "user", "content": q}], tokenize=True,
                                               add_generation_prompt=True, return_tensors="pt", return_dict=True).to("cuda")
    else:
        inputs = tokenizer(ALPACA.format(q, "", ""), return_tensors="pt").to("cuda")
    out = model.generate(**inputs, max_new_tokens=160, do_sample=False, use_cache=True)
    return tokenizer.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()


class LossLog(TrainerCallback):
    def __init__(self):
        self.f = open(OUT / "loss.csv", "w", newline="")
        self.w = csv.writer(self.f)
        self.w.writerow(["step", "loss", "lr"])

    def on_log(self, args, state, control, logs=None, **kw):
        if logs and "loss" in logs:
            self.w.writerow([state.global_step, logs["loss"], logs.get("learning_rate", "")])
            self.f.flush()


t0 = time.time()
model, tokenizer = FastLanguageModel.from_pretrained("unsloth/Llama-3.2-3B-Instruct-bnb-4bit",
                                                     max_seq_length=2048, dtype=None, load_in_4bit=True)
tokenizer = get_chat_template(tokenizer, chat_template="llama-3.1")
model.generation_config.max_length = None
print(f"모델 로드 {time.time() - t0:.0f}초 · GPU 메모리 {torch.cuda.memory_allocated() / 2**30:.2f} GiB", flush=True)

before = {q: {"chat": answer(model, tokenizer, q), "alpaca": answer(model, tokenizer, q, chat=False)} for q in QUESTIONS}
print("학습 전 답 기록", flush=True)

model = FastLanguageModel.get_peft_model(
    model, r=32, target_modules=["q_proj", "k_proj", "v_proj", "o_proj"], lora_alpha=32, lora_dropout=0,
    bias="none", use_gradient_checkpointing="unsloth", random_state=23412, use_rslora=False, loftq_config=None)
trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
total = sum(p.numel() for p in model.parameters())
print(f"학습 파라미터 {trainable:,} / 전체 {total:,} ({trainable / total:.2%})", flush=True)

EOS = tokenizer.eos_token
ds = load_dataset("nlpai-lab/kullm-v2")["train"]
print("KULLM-v2 전체", len(ds), "건", flush=True)
ds = ds.map(lambda ex: {"text": [ALPACA.format(i, x, o) + EOS for i, x, o in zip(ex["instruction"], ex["input"], ex["output"])]},
            batched=True)
sub = ds.shuffle(seed=3407).select(range(5000))

trainer = SFTTrainer(model=model, tokenizer=tokenizer, train_dataset=sub, callbacks=[LossLog()], args=SFTConfig(
    per_device_train_batch_size=2, gradient_accumulation_steps=4, warmup_steps=5, max_steps=300, learning_rate=2e-4,
    fp16=not is_bfloat16_supported(), bf16=is_bfloat16_supported(), logging_steps=1, optim="adamw_8bit",
    weight_decay=0.01, lr_scheduler_type="cosine", seed=3407, output_dir=str(OUT / "ckpt"), report_to="none",
    save_strategy="no", dataset_text_field="text", max_length=2048, dataset_num_proc=2, packing=False))
t1 = time.time()
stats = trainer.train()
print(f"학습 {time.time() - t1:.0f}초 · 마지막 loss {stats.training_loss:.4f}(평균) · 최대 GPU 메모리 "
      f"{torch.cuda.max_memory_reserved() / 2**30:.2f} GiB", flush=True)

model.save_pretrained(HERE / "model")
tokenizer.save_pretrained(HERE / "model")
after = {q: {"chat": answer(model, tokenizer, q), "alpaca": answer(model, tokenizer, q, chat=False)} for q in QUESTIONS}

with open(HERE / "before_after.md", "w") as f:
    f.write("# 학습 전·후 답 (탐욕 디코딩, 최대 160토큰)\n\n")
    for q in QUESTIONS:
        f.write(f"## {q}\n\n")
        for k, label in (("chat", "대화 형식(llama-3.1)"), ("alpaca", "학습 형식(Alpaca)")):
            f.write(f"**{label} · 전**\n\n> {before[q][k].replace(chr(10), chr(10) + '> ')}\n\n")
            f.write(f"**{label} · 후**\n\n> {after[q][k].replace(chr(10), chr(10) + '> ')}\n\n")
json.dump({"before": before, "after": after}, open(OUT / "before_after.json", "w"), ensure_ascii=False, indent=1)

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
rows = list(csv.DictReader(open(OUT / "loss.csv")))
steps, losses = [int(r["step"]) for r in rows], [float(r["loss"]) for r in rows]
avg = [sum(losses[max(0, i - 19):i + 1]) / len(losses[max(0, i - 19):i + 1]) for i in range(len(losses))]
plt.figure(figsize=(8, 4))
plt.plot(steps, losses, alpha=.35, label="step loss")
plt.plot(steps, avg, label="moving avg (20)")
plt.xlabel("step"); plt.ylabel("loss"); plt.title("Llama-3.2-3B + KULLM-v2 LoRA (r=32, 300 steps)"); plt.legend()
plt.tight_layout(); plt.savefig(HERE / "loss.png", dpi=120)
print(f"처음 20 step 평균 {sum(losses[:20]) / 20:.3f} → 마지막 20 step 평균 {sum(losses[-20:]) / 20:.3f} · 전체 {time.time() - t0:.0f}초")
