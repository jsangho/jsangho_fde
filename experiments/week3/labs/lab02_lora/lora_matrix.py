"""3강 실습 02 · LoRA 행렬 이해하기 (강의 lecture/03_lora_matrix.ipynb를 스크립트로).

10×10 행렬을 A(10×R) × B(R×10)로 근사한다. SGD와 AdamW를 비교하고, 강의에 더해
랭크를 1~10으로 바꿔 파라미터 수와 남는 오차를 재고, SVD(이론상 최선의 랭크 R 근사)와 견준다.
실행: venv/bin/python experiments/week3/labs/lab02_lora/lora_matrix.py   (CPU, 몇 초)
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import torch  # noqa: E402
import torch.nn as nn  # noqa: E402
import torch.optim as optim  # noqa: E402

OUT = Path(__file__).parent
torch.manual_seed(0)
N, R, EPOCHS = 10, 4, 2000


def show(m, name):
    print(f"{name}:")
    for row in m:
        print("\t".join(f"{float(x):5.1f}" for x in row))
    print()


def fit(W, r, opt_name, lr=0.01, epochs=EPOCHS, seed=0):
    g = torch.Generator().manual_seed(seed)
    A = torch.randn(W.shape[0], r, generator=g).requires_grad_(True)
    B = torch.randn(r, W.shape[1], generator=g).requires_grad_(True)
    opt = (optim.SGD if opt_name == "sgd" else optim.AdamW)([A, B], lr=lr)
    hist = []
    for _ in range(epochs):
        opt.zero_grad()
        loss = nn.functional.mse_loss(A @ B, W)
        hist.append(loss.item())
        loss.backward()
        opt.step()
    return (A @ B).detach(), hist


W = torch.randint(-10, 11, (N, N), dtype=torch.float32)
print(f"원래 파라미터 {N*N}개, LoRA(R={R}) {2*N*R}개, 비율 {2*N*R/(N*N):.2f}\n")
show(W, "원본 행렬")

approx_sgd, h_sgd = fit(W, R, "sgd")
approx_adam, h_adam = fit(W, R, "adamw")
show(approx_adam, f"AdamW 근사 (R={R})")
print(f"마지막 MSE  SGD {h_sgd[-1]:.3f} · AdamW {h_adam[-1]:.3f}\n")

# 강의에 더해: 랭크별 오차와 SVD 최선값
U, S, Vh = torch.linalg.svd(W)
rows = []
for r in range(1, N + 1):
    best = nn.functional.mse_loss((U[:, :r] * S[:r]) @ Vh[:r], W).item()
    _, h = fit(W, r, "adamw", epochs=3000)
    rows.append((r, 2 * N * r, h[-1], best))
print("랭크 | LoRA 파라미터 | AdamW MSE | SVD 최선 MSE")
for r, p, a, b in rows:
    print(f"{r:4d} | {p:13d} | {a:9.3f} | {b:12.3f}")

fig, ax = plt.subplots(1, 2, figsize=(11, 4))
ax[0].plot(h_sgd, label="SGD"); ax[0].plot(h_adam, label="AdamW")
ax[0].set_yscale("log"); ax[0].set_xlabel("epoch"); ax[0].set_ylabel("MSE"); ax[0].set_title(f"R={R} loss"); ax[0].legend()
ax[1].plot([r for r, *_ in rows], [a for *_, a, _ in rows], "o-", label="AdamW")
ax[1].plot([r for r, *_ in rows], [b for *_, b in rows], "s--", label="SVD best")
ax[1].set_xlabel("rank R"); ax[1].set_ylabel("final MSE"); ax[1].set_title("rank vs error"); ax[1].legend()
fig.tight_layout(); fig.savefig(OUT / "lora_loss.png", dpi=120)
print(f"\n그림: {OUT / 'lora_loss.png'}")
