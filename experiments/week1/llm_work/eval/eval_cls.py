"""행사 제안 유형 분류 평가 (공연 / 체험 / 판매).

입력 데이터: eval/cls_eval.jsonl  (한 줄에 {"id", "question", "answer", "difficulty"})
평가 대상:   llm_work/<module>.py 의 classify_inquiry(client, inquiry)  (기본: llm_cls_v2)

실행할 때마다
- 예측 결과를 eval/runs_cls/<run_id>/predictions.csv 로 저장하고
- 정확도(accuracy), F1(클래스별 + macro), 혼동 행렬(csv, png)을 만들고
- 요약 한 줄을 eval/results/cls_results.csv 에 이어 붙인다. 날짜, 실험 이름, 변경 사항을 함께 남긴다.

예시
  venv/bin/python experiments/week1/llm_work/eval/eval_cls.py --name baseline --changes "v2 초기 실행"
  (--name, --changes 를 생략하면 실행 중에 물어본다)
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
LLM_DIR = EVAL_DIR.parent  # llm_work
PROJECT_ROOT = LLM_DIR.parent.parent.parent  # fde
sys.path.insert(0, str(LLM_DIR))

load_dotenv(PROJECT_ROOT / ".env")

from eval_common import tracked_predict, pop_perf, append_perf  # noqa: E402

RUN_EFFORT = None  # --temperature로 지정. None이면 모델 기본값

DEFAULT_DATA = EVAL_DIR / "cls_eval.jsonl"
RESULTS_DIR = EVAL_DIR / "results"
RESULTS_CSV = RESULTS_DIR / "cls_results.csv"
RUNS_DIR = EVAL_DIR / "runs_cls"

LABELS = ["공연", "체험", "판매"]
UNKNOWN = "미분류"  # 응답에서 세 유형 중 하나를 찾지 못한 경우

RESULT_FIELDS = [
    "date", "time", "run_id", "name", "changes", "module", "prompt_sha",
    "n", "correct", "unknown", "accuracy", "macro_f1",
    "f1_공연", "f1_체험", "f1_판매",
]
PRED_FIELDS = ["id", "difficulty", "question", "answer", "predicted", "correct", "raw"]


# ---------- 데이터와 예측 ----------

def load_dataset(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            for key in ("id", "question", "answer"):
                if key not in row:
                    raise ValueError(f"{path.name} {line_no}행에 '{key}'가 없습니다.")
            if row["answer"] not in LABELS:
                raise ValueError(f"{path.name} {line_no}행의 정답 '{row['answer']}'이(가) 세 유형에 없습니다.")
            rows.append(row)
    return rows


# 결론을 말하는 문장 패턴. 응답에 "체험과 판매가 함께 있지만"처럼 여러 유형이 나와도
# "판매로 분류합니다"처럼 결론을 말하는 표현을 먼저 찾는다.
DECISION_PATTERNS = [
    r"(공연|체험|판매)\s*(?:으로|로)\s*(?:분류|판별|판단|봅니다|볼 수|보겠습니다|처리)",
    r"(공연|체험|판매)\s*유형\s*(?:으로|입니다|이므로|이다|에 해당)",
    r"(?:분류|판별|판단)\s*(?:결과는|유형은|은|는)?\s*(공연|체험|판매)\s*(?:입니다|이다|유형)",
]


def parse_label(text: str) -> str:
    """결론 문장의 유형을 예측으로 본다(v2 파서).

    결론 패턴이 있으면 마지막으로 나온 결론을 쓴다. 결론 패턴이 없을 때만
    응답에 처음 나온 유형 이름을 쓴다. 둘 다 없으면 미분류.
    """
    hits = []
    for pattern in DECISION_PATTERNS:
        for m in re.finditer(pattern, text):
            # 부정 표현이 같은 문장에 붙은 매치는 결론이 아니다 (예: "판매 유형으로 보지 않았습니다").
            tail = re.split(r"[.\n]", text[m.end():m.end() + 30], maxsplit=1)[0]
            if "않" in tail or "아니" in tail:
                continue
            hits.append((m.end(), m.group(1)))
    if hits:
        return max(hits)[1]
    found = [(text.find(label), label) for label in LABELS if label in text]
    if not found:
        return UNKNOWN
    return min(found)[1]


def predict_one(client: anthropic.Anthropic, module, item: dict) -> dict:
    raw = module.classify_inquiry(client, item["question"])
    predicted = parse_label(raw)
    return {
        "id": item["id"],
        "difficulty": item.get("difficulty", ""),
        "question": item["question"],
        "answer": item["answer"],
        "predicted": predicted,
        "correct": int(predicted == item["answer"]),
        "raw": raw,
    }


def run_predictions(items: list[dict], module, workers: int) -> list[dict]:
    client = anthropic.Anthropic(api_key=os.getenv("CLAUDE_API_KEY"))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(lambda it: tracked_predict(predict_one, client, module, it, RUN_EFFORT), items))


# ---------- 지표 ----------

def compute_metrics(rows: list[dict]) -> dict:
    n = len(rows)
    correct = sum(r["correct"] for r in rows)
    unknown = sum(1 for r in rows if r["predicted"] == UNKNOWN)

    # 혼동 행렬: 행 = 정답, 열 = 예측 (세 유형 + 미분류)
    cols = LABELS + [UNKNOWN]
    matrix = {g: {p: 0 for p in cols} for g in LABELS}
    for r in rows:
        matrix[r["answer"]][r["predicted"]] += 1

    per_class = {}
    for label in LABELS:
        tp = matrix[label][label]
        fp = sum(matrix[g][label] for g in LABELS if g != label)
        fn = sum(matrix[label][p] for p in cols if p != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {"precision": precision, "recall": recall, "f1": f1, "support": tp + fn}

    return {
        "n": n,
        "correct": correct,
        "unknown": unknown,
        "accuracy": correct / n if n else 0.0,
        "macro_f1": sum(v["f1"] for v in per_class.values()) / len(LABELS),
        "per_class": per_class,
        "matrix": matrix,
        "cols": cols,
    }


# ---------- 저장 ----------

def write_predictions(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=PRED_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def write_confusion_csv(path: Path, metrics: dict) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["정답\\예측"] + metrics["cols"])
        for gold in LABELS:
            writer.writerow([gold] + [metrics["matrix"][gold][p] for p in metrics["cols"]])


def _korean_font():
    """맑은 고딕이나 나눔고딕이 있으면 그 글꼴을 쓴다. 없으면 None."""
    from matplotlib import font_manager

    candidates = [
        "/mnt/c/Windows/Fonts/malgun.ttf",
        "C:/Windows/Fonts/malgun.ttf",
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return font_manager.FontProperties(fname=path)
    return None


def write_confusion_png(path: Path, metrics: dict, title: str) -> bool:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return False

    font = _korean_font()
    cols = metrics["cols"]
    grid = [[metrics["matrix"][g][p] for p in cols] for g in LABELS]

    fig, ax = plt.subplots(figsize=(6, 5))
    im = ax.imshow(grid, cmap="Blues")
    ax.set_xticks(range(len(cols)))
    ax.set_yticks(range(len(LABELS)))
    ax.set_xticklabels(cols, fontproperties=font)
    ax.set_yticklabels(LABELS, fontproperties=font)
    ax.set_xlabel("예측", fontproperties=font)
    ax.set_ylabel("정답", fontproperties=font)
    ax.set_title(title, fontproperties=font, fontsize=11)
    top = max(max(row) for row in grid) or 1
    for i, row in enumerate(grid):
        for j, value in enumerate(row):
            color = "white" if value > top / 2 else "black"
            ax.text(j, i, str(value), ha="center", va="center", color=color, fontsize=12)
    fig.colorbar(im, ax=ax, fraction=0.046)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return True


def append_summary(row: dict) -> None:
    RESULTS_DIR.mkdir(exist_ok=True)
    is_new = not RESULTS_CSV.exists()
    with RESULTS_CSV.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=RESULT_FIELDS)
        if is_new:
            writer.writeheader()
        writer.writerow(row)


# ---------- 실행 ----------

def rescore_run(run_dir: Path, note: str) -> dict:
    """API를 다시 부르지 않고, 저장된 원문 응답을 현재 파서로 다시 채점한다.
    결과는 run_dir/rescored/ 와 요약 CSV에 따로 남긴다."""
    meta = json.loads((run_dir / "run_meta.json").read_text(encoding="utf-8"))
    with (run_dir / "predictions.csv").open(encoding="utf-8") as f:
        old = list(csv.DictReader(f))

    rows = []
    for r in old:
        predicted = parse_label(r["raw"])
        rows.append({
            "id": r["id"],
            "difficulty": r.get("difficulty", ""),
            "question": r["question"],
            "answer": r["answer"],
            "predicted": predicted,
            "correct": int(predicted == r["answer"]),
            "raw": r["raw"],
        })
    metrics = compute_metrics(rows)
    old_acc = float(meta["metrics"]["accuracy"])

    out_dir = run_dir / "rescored"
    out_dir.mkdir(exist_ok=True)
    now = dt.datetime.now()
    name = f"{meta['name']}-rescored"
    write_predictions(out_dir / "predictions.csv", rows)
    write_confusion_csv(out_dir / "confusion_matrix.csv", metrics)
    write_confusion_png(
        out_dir / "confusion_matrix.png",
        metrics,
        f"{name} · acc {metrics['accuracy']:.3f} · macro F1 {metrics['macro_f1']:.3f}",
    )
    (out_dir / "run_meta.json").write_text(
        json.dumps({
            "source_run": run_dir.name,
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M:%S"),
            "name": name,
            "changes": note,
            "module": meta["module"],
            "prompt_sha": meta["prompt_sha"],
            "accuracy_before": old_acc,
            "metrics": {k: metrics[k] for k in ("n", "correct", "unknown", "accuracy", "macro_f1", "per_class")},
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    append_summary({
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M:%S"),
        "run_id": f"{run_dir.name}_rescored",
        "name": name,
        "changes": note,
        "module": meta["module"],
        "prompt_sha": meta["prompt_sha"],
        "n": metrics["n"],
        "correct": metrics["correct"],
        "unknown": metrics["unknown"],
        "accuracy": f"{metrics['accuracy']:.4f}",
        "macro_f1": f"{metrics['macro_f1']:.4f}",
        "f1_공연": f"{metrics['per_class']['공연']['f1']:.4f}",
        "f1_체험": f"{metrics['per_class']['체험']['f1']:.4f}",
        "f1_판매": f"{metrics['per_class']['판매']['f1']:.4f}",
    })
    print(f"[재채점] {run_dir.name}: 정확도 {old_acc:.4f} → {metrics['accuracy']:.4f} "
          f"({metrics['correct']}/{metrics['n']}), macro F1 {metrics['macro_f1']:.4f}")
    changed = [(a["id"], a["predicted"], b["predicted"]) for a, b in zip(old, rows) if a.get("predicted") != b["predicted"]]
    for cid, before, after in changed:
        print(f"  {cid}: 예측 {before} → {after}")
    return metrics


def ask(prompt: str, default: str = "") -> str:
    """터미널에서 실행하면 입력을 받고, 입력 없이 실행하면 기본값을 쓴다."""
    if not sys.stdin.isatty():
        return default
    return input(prompt).strip() or default


def main() -> None:
    parser = argparse.ArgumentParser(description="행사 제안 유형 분류 평가 (accuracy, F1, 혼동 행렬)")
    parser.add_argument("--name", default=None, help="실험 이름. 예: baseline, v2-fewshot")
    parser.add_argument("--changes", default=None, help="이번 실험에서 바뀐 점. 예: 경계 사례 예시 추가")
    parser.add_argument("--module", default="llm_cls_v2", help="평가할 분류 모듈 이름 (llm_work 안)")
    parser.add_argument("--data", default=str(DEFAULT_DATA), help="평가 데이터 jsonl 경로")
    parser.add_argument("--limit", type=int, default=None, help="앞에서 N개만 평가 (스모크 테스트용)")
    parser.add_argument("--workers", type=int, default=5, help="동시 API 호출 수")
    parser.add_argument("--rescore", default=None, metavar="RUN_ID",
                        help="기존 실험 폴더 이름. API를 다시 부르지 않고 저장된 응답을 현재 파서로 다시 채점")
    parser.add_argument("--effort", type=str, default=None, help="output_config.effort: low, medium, high 등. 비우면 기본값")
    args = parser.parse_args()
    global RUN_EFFORT
    RUN_EFFORT = args.effort

    if args.rescore:
        rescore_run(RUNS_DIR / args.rescore, "파서 개선: 결론 문장 우선, API 재호출 없음")
        return

    name = args.name or ask("실험 이름 (예: baseline): ", default="run")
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
                f"{metrics['accuracy']:.4f}", perf, changes)

    write_predictions(run_dir / "predictions.csv", rows)
    write_confusion_csv(run_dir / "confusion_matrix.csv", metrics)
    png_ok = write_confusion_png(
        run_dir / "confusion_matrix.png",
        metrics,
        f"{name} · acc {metrics['accuracy']:.3f} · macro F1 {metrics['macro_f1']:.3f}",
    )
    (run_dir / "run_meta.json").write_text(
        json.dumps(
            {
                "run_id": run_id,
                "date": now.strftime("%Y-%m-%d"),
                "time": now.strftime("%H:%M:%S"),
                "name": name,
                "changes": changes,
                "module": args.module,
                "prompt_sha": prompt_sha,
                "data": Path(args.data).name,
                "metrics": {k: metrics[k] for k in ("n", "correct", "unknown", "accuracy", "macro_f1", "per_class")},
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    append_summary({
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M:%S"),
        "run_id": run_id,
        "name": name,
        "changes": changes,
        "module": args.module,
        "prompt_sha": prompt_sha,
        "n": metrics["n"],
        "correct": metrics["correct"],
        "unknown": metrics["unknown"],
        "accuracy": f"{metrics['accuracy']:.4f}",
        "macro_f1": f"{metrics['macro_f1']:.4f}",
        "f1_공연": f"{metrics['per_class']['공연']['f1']:.4f}",
        "f1_체험": f"{metrics['per_class']['체험']['f1']:.4f}",
        "f1_판매": f"{metrics['per_class']['판매']['f1']:.4f}",
    })

    print(f"정확도 {metrics['accuracy']:.4f} ({metrics['correct']}/{metrics['n']}) · macro F1 {metrics['macro_f1']:.4f}")
    for label in LABELS:
        c = metrics["per_class"][label]
        print(f"  {label}: F1 {c['f1']:.4f} (정밀도 {c['precision']:.3f}, 재현율 {c['recall']:.3f}, 정답 {c['support']}개)")
    print(f"미분류 {metrics['unknown']}개")
    print(f"결과: {RESULTS_CSV}")
    print(f"실험 폴더: {run_dir}")
    if not png_ok:
        print("matplotlib이 없어 혼동 행렬 이미지는 만들지 못했습니다. confusion_matrix.csv를 확인하세요.")


if __name__ == "__main__":
    main()
