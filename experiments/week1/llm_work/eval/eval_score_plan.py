"""행사 계획 채점 평가 (계획 완성도, 운영 위험. 각 0~2).

입력: eval/scoring_eval.jsonl  ({"id", "question", "answer": {"계획완성도": n, "운영위험": n}})
평가 대상: llm_work/<module>.py 의 score_plan(client, inquiry)  (기본: llm_scoring_plan_v2)

지표: 항목별 정확도(accuracy), 항목별 macro F1, 혼동 행렬(3x3, csv와 png).
결과: eval/results/score_results.csv 에 실험마다 한 줄씩 누적, eval/runs_score/<실험> 에 예측과 행렬 저장.

예시
  venv/bin/python experiments/week1/llm_work/eval/eval_score_plan.py --name baseline --module llm_scoring_plan_v1 --changes "v1 베이스라인"
"""

import argparse
import csv
import datetime as dt
import hashlib
import importlib
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic
from dotenv import load_dotenv

EVAL_DIR = Path(__file__).resolve().parent
LLM_DIR = EVAL_DIR.parent
PROJECT_ROOT = LLM_DIR.parent.parent.parent
sys.path.insert(0, str(LLM_DIR))
sys.path.insert(0, str(EVAL_DIR))

load_dotenv(PROJECT_ROOT / ".env")

from eval_common import tracked_predict, pop_perf, append_perf  # noqa: E402

RUN_EFFORT = None  # --temperature로 지정. None이면 모델 기본값

DIMS = ["계획완성도", "운영위험"]
SCORES = [0, 1, 2]
DEFAULT_DATA = EVAL_DIR / "scoring_eval.jsonl"
RESULTS_DIR = EVAL_DIR / "results"
RESULTS_CSV = RESULTS_DIR / "score_results.csv"
RUNS_DIR = EVAL_DIR / "runs_score"
RESULT_FIELDS = ["date", "time", "run_id", "name", "changes", "module", "prompt_sha", "n", "unknown",
                 "acc_계획완성도", "acc_운영위험", "f1_계획완성도", "f1_운영위험", "f1_macro"]


def load_dataset(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            for dim in DIMS:
                if row["answer"].get(dim) not in SCORES:
                    raise ValueError(f"{path.name} {line_no}행 {dim} 정답이 0~2가 아닙니다.")
            rows.append(row)
    return rows


def parse_scores(text: str) -> dict:
    out = {}
    patterns = {"계획완성도": r"계획\s*완성도\s*[:：]\s*([012])", "운영위험": r"운영\s*위험\s*[:：]\s*([012])"}
    for dim, pat in patterns.items():
        m = re.search(pat, text)
        out[dim] = int(m.group(1)) if m else None
    return out


def predict_one(client, module, item: dict) -> dict:
    raw = module.score_plan(client, item["question"])
    pred = parse_scores(raw)
    return {
        "id": item["id"],
        "question": item["question"],
        "gold": item["answer"],
        "pred": pred,
        "raw": raw,
    }


def run_predictions(items, module, workers):
    client = anthropic.Anthropic(api_key=os.getenv("CLAUDE_API_KEY"))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(lambda it: tracked_predict(predict_one, client, module, it, RUN_EFFORT), items))


def _f1_for_dim(rows: list[dict], dim: str) -> tuple[float, float, dict]:
    """정확도, macro F1, 혼동 행렬(행 정답, 열 예측). 예측이 없는 경우는 별도 열 없이 오답으로 센다."""
    matrix = {g: {p: 0 for p in SCORES} for g in SCORES}
    correct = 0
    for r in rows:
        g = r["gold"][dim]
        p = r["pred"][dim]
        if p is not None:
            matrix[g][p] += 1
        correct += int(p == g)
    f1s = []
    for c in SCORES:
        tp = matrix[c][c]
        fp = sum(matrix[g][c] for g in SCORES if g != c)
        fn = sum(matrix[c][p] for p in SCORES if p != c) + sum(1 for r in rows if r["gold"][dim] == c and r["pred"][dim] is None)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1s.append(2 * precision * recall / (precision + recall) if precision + recall else 0.0)
    n = len(rows)
    return correct / n if n else 0.0, sum(f1s) / len(f1s), matrix


def compute_metrics(rows: list[dict]) -> dict:
    out = {"n": len(rows), "unknown": sum(1 for r in rows for d in DIMS if r["pred"][d] is None)}
    for dim in DIMS:
        acc, f1, matrix = _f1_for_dim(rows, dim)
        out[dim] = {"accuracy": acc, "macro_f1": f1, "matrix": matrix}
    out["f1_macro"] = sum(out[d]["macro_f1"] for d in DIMS) / len(DIMS)
    return out


def write_predictions(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "question", "gold_계획완성도", "pred_계획완성도", "gold_운영위험", "pred_운영위험", "raw"])
        for r in rows:
            w.writerow([r["id"], r["question"], r["gold"]["계획완성도"], r["pred"]["계획완성도"],
                        r["gold"]["운영위험"], r["pred"]["운영위험"], r["raw"]])


def write_matrices(run_dir: Path, metrics: dict, name: str) -> bool:
    with (run_dir / "confusion_matrix.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        for dim in DIMS:
            w.writerow([dim, "예측 0", "예측 1", "예측 2"])
            for g in SCORES:
                w.writerow([f"정답 {g}"] + [metrics[dim]["matrix"][g][p] for p in SCORES])
            w.writerow([])
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from eval_cls import _korean_font
    except ImportError:
        return False
    font = _korean_font()
    fig, axes = plt.subplots(1, 2, figsize=(9, 4))
    for ax, dim in zip(axes, DIMS):
        grid = [[metrics[dim]["matrix"][g][p] for p in SCORES] for g in SCORES]
        im = ax.imshow(grid, cmap="Blues")
        ax.set_xticks(range(3))
        ax.set_yticks(range(3))
        ax.set_xticklabels(["0", "1", "2"])
        ax.set_yticklabels(["0", "1", "2"])
        ax.set_xlabel("예측", fontproperties=font)
        ax.set_ylabel("정답", fontproperties=font)
        ax.set_title(f"{dim} · acc {metrics[dim]['accuracy']:.3f}", fontproperties=font, fontsize=10)
        top = max(max(r) for r in grid) or 1
        for i, row in enumerate(grid):
            for j, v in enumerate(row):
                ax.text(j, i, str(v), ha="center", va="center", fontsize=12,
                        color="white" if v > top / 2 else "black")
        fig.colorbar(im, ax=ax, fraction=0.046)
    fig.suptitle(name, fontproperties=font, fontsize=11)
    fig.tight_layout()
    fig.savefig(run_dir / "confusion_matrix.png", dpi=150)
    plt.close(fig)
    return True


def append_summary(row: dict) -> None:
    RESULTS_DIR.mkdir(exist_ok=True)
    is_new = not RESULTS_CSV.exists()
    with RESULTS_CSV.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=RESULT_FIELDS)
        if is_new:
            w.writeheader()
        w.writerow(row)


def ask(prompt: str, default: str = "") -> str:
    if not sys.stdin.isatty():
        return default
    return input(prompt).strip() or default


def main() -> None:
    parser = argparse.ArgumentParser(description="행사 계획 채점 평가")
    parser.add_argument("--name", default=None)
    parser.add_argument("--changes", default=None)
    parser.add_argument("--module", default="llm_scoring_plan_v2")
    parser.add_argument("--data", default=str(DEFAULT_DATA))
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--effort", type=str, default=None, help="output_config.effort: low, medium, high 등. 비우면 기본값")
    args = parser.parse_args()
    global RUN_EFFORT
    RUN_EFFORT = args.effort

    name = args.name or ask("실험 이름: ", default="run")
    changes = args.changes if args.changes is not None else ask("이번 실험에서 바뀐 점: ", default="")

    module = importlib.import_module(args.module)
    prompt_sha = hashlib.sha1(module.SYSTEM_PROMPT.encode("utf-8")).hexdigest()[:8]
    items = load_dataset(Path(args.data))
    if args.limit:
        items = items[: args.limit]

    now = dt.datetime.now()
    run_id = f"{now:%Y%m%d-%H%M%S}_{name}"
    run_dir = RUNS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    print(f"[실행] {run_id} · 모듈 {args.module} · 프롬프트 {prompt_sha} · {len(items)}문항")

    rows = run_predictions(items, module, args.workers)
    perf = pop_perf(rows)
    metrics = compute_metrics(rows)
    append_perf(run_id, name, Path(args.data).name, args.module, args.effort, metrics["n"],
                f"{metrics['f1_macro']:.4f}", perf, changes)
    write_predictions(run_dir / "predictions.csv", rows)
    png_ok = write_matrices(run_dir, metrics, f"{name} · {args.module}")
    (run_dir / "run_meta.json").write_text(json.dumps({
        "run_id": run_id, "date": now.strftime("%Y-%m-%d"), "time": now.strftime("%H:%M:%S"),
        "name": name, "changes": changes, "module": args.module, "prompt_sha": prompt_sha,
        "data": Path(args.data).name,
        "metrics": {k: metrics[k] for k in ("n", "unknown", "f1_macro")}
        | {d: {"accuracy": metrics[d]["accuracy"], "macro_f1": metrics[d]["macro_f1"]} for d in DIMS},
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    append_summary({
        "date": now.strftime("%Y-%m-%d"), "time": now.strftime("%H:%M:%S"), "run_id": run_id,
        "name": name, "changes": changes, "module": args.module, "prompt_sha": prompt_sha,
        "n": metrics["n"], "unknown": metrics["unknown"],
        "acc_계획완성도": f"{metrics['계획완성도']['accuracy']:.4f}",
        "acc_운영위험": f"{metrics['운영위험']['accuracy']:.4f}",
        "f1_계획완성도": f"{metrics['계획완성도']['macro_f1']:.4f}",
        "f1_운영위험": f"{metrics['운영위험']['macro_f1']:.4f}",
        "f1_macro": f"{metrics['f1_macro']:.4f}",
    })

    print(f"계획 완성도: 정확도 {metrics['계획완성도']['accuracy']:.4f} · macro F1 {metrics['계획완성도']['macro_f1']:.4f}")
    print(f"운영 위험:   정확도 {metrics['운영위험']['accuracy']:.4f} · macro F1 {metrics['운영위험']['macro_f1']:.4f}")
    print(f"미분류(파싱 실패) {metrics['unknown']}개")
    print(f"결과: {RESULTS_CSV}")
    print(f"실험 폴더: {run_dir}")
    if not png_ok:
        print("matplotlib이 없어 이미지는 만들지 못했습니다. confusion_matrix.csv를 확인하세요.")


if __name__ == "__main__":
    main()
