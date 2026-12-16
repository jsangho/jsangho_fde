"""outputs/loss.csv로 loss.png를 그린다 (finetune.py 끝부분과 같은 그림, 따로 다시 그릴 때)."""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).parent
rows = list(csv.DictReader(open(HERE / "outputs" / "loss.csv")))
steps, losses = [int(r["step"]) for r in rows], [float(r["loss"]) for r in rows]
avg = [sum(losses[max(0, i - 19):i + 1]) / len(losses[max(0, i - 19):i + 1]) for i in range(len(losses))]
plt.figure(figsize=(8, 4))
plt.plot(steps, losses, alpha=.35, label="step loss")
plt.plot(steps, avg, label="moving avg (20)")
plt.xlabel("step"); plt.ylabel("loss"); plt.title("Llama-3.2-3B + KULLM-v2 LoRA (r=32, 300 steps)"); plt.legend()
plt.tight_layout(); plt.savefig(HERE / "loss.png", dpi=120)
print(f"step {len(losses)}개 · 처음 20 step 평균 {sum(losses[:20]) / 20:.3f} → 마지막 20 step 평균 {sum(losses[-20:]) / 20:.3f}")
