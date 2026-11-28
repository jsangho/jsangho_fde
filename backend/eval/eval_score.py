#!/usr/bin/env python3
"""AI 문의 채점 평가: 정보 완성도 점수(0/1/2)의 정확도, macro F1, 혼동행렬, MAE.

사용 예:
  /home/sangho/fde/venv/bin/python it_web/eval/eval_score.py --scorer v2 --limit 3 --name smoke --changes "smoke test"
  /home/sangho/fde/venv/bin/python it_web/eval/eval_score.py --scorer baseline --name score_baseline --changes "..."

채점기 (실험 대상 원본을 import해서 그대로 쓴다)
  baseline: llm_scoring.score_inquiry(client, 문의). 문의 원문만 입력. 지표는 "정보 충분성" 하나만 예측한다.
            나머지 5개 지표는 "미평가"로 두고 지표 계산에서 뺀다.
  v2:       llm_scoring_v2 파이프라인 그대로: classify_inquiry -> extract_info(분류 결과 반영) -> score_inquiry.
            6개 지표를 모두 예측한다.

지표 (지표마다 따로 계산)
  accuracy        : 정답(gold)과 예측이 같은 비율. 예측 누락/오류는 틀린 것으로 센다.
  macro F1        : 클래스 0, 1, 2의 F1 평균. 정의되지 않은 F1(분모 0)은 0으로 둔다.
  혼동행렬        : 행 = gold 0/1/2, 열 = 예측 0/1/2 + "오류". 오류 열로 모든 문항이 빠짐없이 세어진다.
  MAE             : 예측이 있는 문항의 |예측 - 정답| 평균 (서수 척도: 2를 0으로 틀리면 1을 틀리는 것보다 나쁨).
  full_match      : 평가한 6개 지표가 모두 맞은 문항 비율 (v2만).
  error_count     : 평가 대상 (문항 x 지표) 셀 중 예측이 없거나 잘못된 개수 (API 오류 포함).

산출물
  runs_score/<run_id>/ : run.json, predictions.jsonl, metrics.json,
                         confusion_<지표영문slug>.csv, confusion_<지표영문slug>.png
  results/results_score.csv : 누적 로그 (append-only, 헤더가 다르면 중단)
"""

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import anthropic
import matplotlib

matplotlib.use("Agg")  # 창 없이 PNG만 저장
import matplotlib.pyplot as plt  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

EVAL_DIR = Path(__file__).resolve().parent
PROJECT_DIR = EVAL_DIR.parent.parent
LLM_DIR = PROJECT_DIR / "experiments" / "week1" / "llm"
sys.path.insert(0, str(LLM_DIR))  # 실험 대상 llm_scoring.py, llm_scoring_v2.py 를 가져오기 위함
import llm_scoring as B  # noqa: E402  (베이스라인: 원본 그대로 사용)
import llm_scoring_v2 as V2  # noqa: E402  (v2: 원본 파이프라인 그대로 사용)
import llm_scoring_v3 as V3  # noqa: E402  (v3: 오류 분석 반영 루브릭)
import llm_cls_v2 as C2  # noqa: E402  (v2 1단계 분류 프롬프트 해시용)
import llm_extract_v2 as E2  # noqa: E402  (v2 2단계 추출 프롬프트 해시용)

load_dotenv(PROJECT_DIR / ".env")

MODEL = "claude-haiku-5-5"
DEFAULT_DATA = EVAL_DIR / "score_eval.jsonl"
RESULTS_CSV = EVAL_DIR / "results" / "results_score.csv"
RUNS_DIR = EVAL_DIR / "runs_score"
SCORERS = ["baseline", "v2", "v3"]
METRICS = V2.METRICS  # 정보 충분성, 증상 구체성, 환경·조건 명시, 영향 범위 명시, 추출 정합성, 분류 적합성
BASELINE_METRICS = ["정보 충분성"]
NOT_EVALUATED = "미평가"
CLASSES = [0, 1, 2]
ERR = "오류"
COL_LABELS = ["0", "1", "2", ERR]
SLUG = {
    "정보 충분성": "info_sufficiency",
    "증상 구체성": "symptom_specificity",
    "환경·조건 명시": "environment_conditions",
    "영향 범위 명시": "impact_scope",
    "추출 정합성": "extraction_consistency",
    "분류 적합성": "classification_fit",
}
# 결과 CSV 열 이름용 (공백 제거): 예) acc_정보충분성, f1_환경·조건명시
KEY = {m: m.replace(" ", "") for m in METRICS}
CSV_COLUMNS = (["date", "run_id", "name", "changes", "scorer", "model", "prompt_hash", "data_file", "n",
                "metrics_evaluated", "acc_mean", "macro_f1_mean"]
               + [c for m in METRICS for c in (f"acc_{KEY[m]}", f"f1_{KEY[m]}")]
               + ["full_match", "mae_mean", "error_count", "run_dir"])
# 키/모델 문제는 재시도해도 소용없으므로 전체 실행을 멈춘다.
FATAL_ERRORS = (anthropic.AuthenticationError, anthropic.PermissionDeniedError, anthropic.NotFoundError)


# ---------- 입력 ----------

def parse_args():
    ap = argparse.ArgumentParser(description="AI 문의 채점 평가 (지표별 정확도, F1, 혼동행렬, MAE)")
    ap.add_argument("--scorer", choices=SCORERS, required=True, help="baseline: llm_scoring.py, v2: llm_scoring_v2.py, v3: llm_scoring_v3.py")
    ap.add_argument("--data", default=str(DEFAULT_DATA))
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--name", default=None)
    ap.add_argument("--changes", default=None)
    args = ap.parse_args()
    if args.workers < 1:
        ap.error("--workers는 1 이상이어야 합니다.")
    if args.limit is not None and args.limit < 1:
        ap.error("--limit은 1 이상이어야 합니다.")
    return args


def resolve_name_changes(args):
    interactive = sys.stdin.isatty()
    name, changes = args.name, args.changes
    if name is None and interactive:
        name = input("실험 이름: ")
    if changes is None and interactive:
        changes = input("직전 실행 이후 바뀐 점: ")
    if not name or not name.strip():
        print("[경고] 실험 이름이 없어 'run'을 사용합니다.", file=sys.stderr)
        name = "run"
    if not changes or not changes.strip():
        print("[경고] 변경 설명이 없어 '(none)'을 사용합니다.", file=sys.stderr)
        changes = "(none)"
    return name.strip(), changes.strip()


def load_dataset(path, limit):
    items = []
    with open(path, encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            if not line.strip():
                continue
            rec = json.loads(line)
            scores = rec["scores"]
            if list(scores) != METRICS:
                raise SystemExit(f"[중단] {path}:{lineno} 지표 목록이 다릅니다: {list(scores)}")
            for m in METRICS:
                if scores[m] not in CLASSES:
                    raise SystemExit(f"[중단] {path}:{lineno} {m} 정답이 0/1/2가 아닙니다: {scores[m]}")
            items.append(rec)
    if limit is not None:
        items = items[:limit]
    if not items:
        raise SystemExit(f"[중단] 평가할 문항이 없습니다: {path}")
    return items


# ---------- 클라이언트 / 유틸 ----------

def make_client():
    key = os.getenv("CLAUDE_API_KEY")
    if not key:
        raise SystemExit("CLAUDE_API_KEY가 .env에 설정되어 있지 않습니다.")
    return anthropic.Anthropic(api_key=key, max_retries=0)  # 자동 재시도 없음


def scrub(msg):
    key = os.getenv("CLAUDE_API_KEY")
    return msg.replace(key, "***") if key else msg


def describe_error(e):
    return f"{type(e).__name__}: {scrub(str(e))}"


def sha12(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def parse_baseline_score(text):
    """llm_scoring.py는 점수 숫자만 응답하도록 되어 있다. 첫 0/1/2 숫자를 점수로 읽는다."""
    m = re.search(r"(?<!\d)([012])(?!\d)", text)
    return int(m.group(1)) if m else None


# ---------- 채점기 (원본 함수 호출) ----------

def score_baseline(client, inquiry):
    text = B.score_inquiry(client, inquiry)  # 원본 SYSTEM_PROMPT, max_tokens 1024 그대로
    pred = {m: NOT_EVALUATED for m in METRICS}
    pred["정보 충분성"] = parse_baseline_score(text)
    return {"classify_label": None, "extraction": None, "reasoning": text, "pred": pred}


def score_v2(client, inquiry):
    _, label = V2.classify_inquiry(client, inquiry)          # 1단계: 분류
    _, extraction = V2.extract_info(client, inquiry, label)  # 2단계: 추출 (분류 결과 반영)
    reasoning, scores = V2.score_inquiry(client, inquiry, label, extraction)  # 3단계: 6지표 채점
    return {"classify_label": label, "extraction": extraction, "reasoning": reasoning,
            "pred": {m: scores.get(m) for m in METRICS}}


def score_v3(client, inquiry):
    _, label = V2.classify_inquiry(client, inquiry)          # 1단계: 분류 (v2와 동일)
    _, extraction = V2.extract_info(client, inquiry, label)  # 2단계: 추출 (v2와 동일)
    reasoning, scores = V3.score_inquiry(client, inquiry, label, extraction)  # 3단계: v3 루브릭
    return {"classify_label": label, "extraction": extraction, "reasoning": reasoning,
            "pred": {m: scores.get(m) for m in METRICS}}


def process_item(client, item, scorer):
    gold = item["scores"]
    base = {"id": item["id"], "question": item["question"], "gold": gold}
    try:
        out = score_baseline(client, item["question"]) if scorer == "baseline" else (score_v3(client, item["question"]) if scorer == "v3" else score_v2(client, item["question"]))
        return {**base, **out, "error": None}
    except FATAL_ERRORS:
        raise  # 인증/모델 오류는 전체 중단
    except Exception as e:  # 개별 문항 오류는 기록하고 계속 진행
        pred = {m: NOT_EVALUATED for m in METRICS} if scorer == "baseline" else {m: None for m in METRICS}
        if scorer == "baseline":
            pred["정보 충분성"] = None
        return {**base, "classify_label": None, "extraction": None, "reasoning": "", "pred": pred,
                "error": describe_error(e)}


def run_parallel(client, items, scorer, workers):
    results = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {ex.submit(process_item, client, it, scorer): it["id"] for it in items}
        try:
            for fut in as_completed(futures):
                rec = fut.result()  # 인증/모델 오류면 여기서 예외가 올라온다
                results[rec["id"]] = rec
                done = len(results)
                if done % 10 == 0 or done == len(items):
                    print(f"  진행 {done}/{len(items)}", flush=True)
        except FATAL_ERRORS as e:
            ex.shutdown(wait=False, cancel_futures=True)
            raise SystemExit(f"[중단] 인증 또는 모델 오류: {describe_error(e)}\n"
                             "API 키/모델 설정을 확인하세요. 다른 모델로 재시도하지 않습니다.")
    return [results[it["id"]] for it in items]  # 입력 순서 유지


# ---------- 지표 ----------

def metric_stats(records, metric):
    """한 지표의 정확도, 클래스별 F1, macro F1, 혼동행렬(행=gold 0/1/2, 열=예측 0/1/2/오류), MAE."""
    matrix = {g: {c: 0 for c in COL_LABELS} for g in CLASSES}
    errors = 0
    correct = 0
    abs_err = []
    for r in records:
        g = r["gold"][metric]
        p = r["pred"][metric]
        if p in CLASSES:
            matrix[g][str(p)] += 1
            correct += int(p == g)
            abs_err.append(abs(p - g))
        else:
            matrix[g][ERR] += 1
            errors += 1
    n = len(records)
    f1 = {}
    for c in CLASSES:
        tp = matrix[c][str(c)]
        fp = sum(matrix[g][str(c)] for g in CLASSES if g != c)  # 오류 열은 어느 클래스의 FP도 아님
        fn = sum(matrix[c][str(k)] for k in CLASSES if k != c) + matrix[c][ERR]
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1[c] = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    support = {c: sum(matrix[c].values()) for c in CLASSES}
    for c in CLASSES:  # 행 합계가 정답 개수와 같아야 한다
        assert support[c] == sum(1 for r in records if r["gold"][metric] == c)
    return {
        "n": n,
        "accuracy": correct / n if n else 0.0,
        "macro_f1": sum(f1.values()) / len(CLASSES),
        "f1_per_class": {str(c): f1[c] for c in CLASSES},
        "mae": (sum(abs_err) / len(abs_err)) if abs_err else None,
        "error_count": errors,
        "support": {str(c): support[c] for c in CLASSES},
        "matrix": {str(g): {k: matrix[g][k] for k in COL_LABELS} for g in CLASSES},
    }


def compute_metrics(records, scorer):
    evaluated = BASELINE_METRICS if scorer == "baseline" else METRICS
    per = {m: metric_stats(records, m) for m in evaluated}
    n = len(records)
    maes = [per[m]["mae"] for m in evaluated if per[m]["mae"] is not None]
    if scorer in ("v2", "v3"):
        full = sum(1 for r in records if all(r["pred"][m] == r["gold"][m] for m in METRICS))
        full_match = full / n if n else 0.0
    else:
        full_match = None
    overall = {
        "acc_mean": sum(per[m]["accuracy"] for m in evaluated) / len(evaluated),
        "macro_f1_mean": sum(per[m]["macro_f1"] for m in evaluated) / len(evaluated),
        "full_match": full_match,
        "mae_mean": (sum(maes) / len(maes)) if maes else None,
        "error_count": sum(per[m]["error_count"] for m in evaluated),
    }
    return {"n": n, "metrics_evaluated": evaluated, "per_metric": per, "overall": overall}


# ---------- 파일 ----------

def check_results_header():
    """헤더가 다르면 API를 쓰기 전에 중단한다. 자동으로 덮어쓰지 않는다."""
    if not RESULTS_CSV.exists() or RESULTS_CSV.stat().st_size == 0:
        return
    with open(RESULTS_CSV, newline="", encoding="utf-8") as f:
        header = next(csv.reader(f), [])
    if header != CSV_COLUMNS:
        raise SystemExit(f"[중단] {RESULTS_CSV} 헤더가 스키마와 다릅니다. 자동으로 덮어쓰지 않습니다.")


def append_results_row(row):
    RESULTS_CSV.parent.mkdir(exist_ok=True)
    new_file = not RESULTS_CSV.exists() or RESULTS_CSV.stat().st_size == 0
    with open(RESULTS_CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        if new_file:
            w.writeheader()
        w.writerow(row)
        f.flush()
        os.fsync(f.fileno())


def sanitize(name):
    return re.sub(r"[^0-9A-Za-z가-힣_-]+", "-", name).strip("-") or "run"


def fmt(v):
    return "" if v is None else (f"{v:.4f}" if isinstance(v, float) else str(v))


def write_confusion_csv(path, matrix):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["정답\\예측"] + COL_LABELS + ["합계"])
        for g in CLASSES:
            vals = [matrix[str(g)][k] for k in COL_LABELS]
            w.writerow([f"정답 {g}"] + vals + [sum(vals)])


def save_confusion_png(path, metric, matrix, n):
    data = [[matrix[str(g)][k] for k in COL_LABELS] for g in CLASSES]
    vmax = max(max(r) for r in data) or 1
    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    im = ax.imshow(data, cmap="Blues", vmin=0, vmax=vmax)
    ax.set_xticks(range(len(COL_LABELS)))
    ax.set_xticklabels(["0", "1", "2", "Error"])  # 그림은 영문 라벨 (한글 폰트 없음)
    ax.set_yticks(range(len(CLASSES)))
    ax.set_yticklabels([str(c) for c in CLASSES])
    for i in range(len(CLASSES)):
        for j in range(len(COL_LABELS)):
            ax.text(j, i, str(data[i][j]), ha="center", va="center", fontsize=13,
                    color="white" if data[i][j] > vmax / 2 else "black")
    ax.set_title(f"{SLUG[metric]} confusion (n={n})")
    ax.set_xlabel("Pred")
    ax.set_ylabel("Gold")
    fig.colorbar(im, ax=ax, fraction=0.046)
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def matrix_text(metric, matrix):
    head = f"[{metric}]  정답\\예측  " + "".join(f"{k:>6}" for k in COL_LABELS) + "    합계"
    lines = [head]
    for g in CLASSES:
        vals = [matrix[str(g)][k] for k in COL_LABELS]
        lines.append(f"  gold {g:<6}" + "".join(f"{v:>6}" for v in vals) + f"{sum(vals):>8}")
    return "\n".join(lines)


def prompt_info(scorer):
    if scorer == "baseline":
        return {"llm_scoring.SYSTEM_PROMPT": sha12(B.SYSTEM_PROMPT)}
    if scorer == "v3":
        return {"llm_scoring_v3.SCORING_SYSTEM_PROMPT": sha12(V3.SCORING_SYSTEM_PROMPT),
                "llm_cls_v2.SYSTEM_PROMPT": sha12(C2.SYSTEM_PROMPT),
                "llm_extract_v2.EXTRACT_SYSTEM_PROMPT": sha12(E2.EXTRACT_SYSTEM_PROMPT)}
    return {"llm_scoring_v2.SCORING_SYSTEM_PROMPT": sha12(V2.SCORING_SYSTEM_PROMPT),
            "llm_cls_v2.SYSTEM_PROMPT": sha12(C2.SYSTEM_PROMPT),
            "llm_extract_v2.EXTRACT_SYSTEM_PROMPT": sha12(E2.EXTRACT_SYSTEM_PROMPT)}


def combined_hash(parts):
    return sha12("\n".join(parts.values()))


def make_row(meta, m, run_dir_name):
    per = m["per_metric"]
    row = {"date": meta["date"], "run_id": meta["run_id"], "name": meta["name"],
           "changes": meta["changes"], "scorer": meta["scorer"], "model": MODEL,
           "prompt_hash": meta["prompt_hash"], "data_file": meta["data_file"], "n": m["n"],
           "metrics_evaluated": ";".join(m["metrics_evaluated"]),
           "acc_mean": fmt(m["overall"]["acc_mean"]), "macro_f1_mean": fmt(m["overall"]["macro_f1_mean"]),
           "full_match": fmt(m["overall"]["full_match"]), "mae_mean": fmt(m["overall"]["mae_mean"]),
           "error_count": m["overall"]["error_count"], "run_dir": run_dir_name}
    for metric in METRICS:
        s = per.get(metric)
        row[f"acc_{KEY[metric]}"] = fmt(s["accuracy"]) if s else ""
        row[f"f1_{KEY[metric]}"] = fmt(s["macro_f1"]) if s else ""
    return row


def run_meta_text(meta, m):
    if meta["scorer"] == "baseline":
        note = ("베이스라인은 정보 충분성 지표만 예측한다. 나머지 5개 지표는 미평가이며 지표 계산에서 제외한다. "
                "MAE와 full_match는 6개 지표 기준이 아니므로 베이스라인에서 full_match는 비운다.")
    else:
        note = "v2는 6개 지표를 모두 예측한다. 예측이 없거나 잘못된 셀은 오류로 세고 MAE 계산에서는 제외한다."
    return note


def finish_run(meta, records):
    n = len(records)
    m = compute_metrics(records, meta["scorer"])
    run_dir = RUNS_DIR / meta["run_id"]
    run_dir.mkdir(parents=True, exist_ok=False)
    (run_dir / "run.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    with open(run_dir / "predictions.jsonl", "w", encoding="utf-8") as fh:
        for r in records:
            out = {"id": r["id"], "question": r["question"], "gold": r["gold"], "pred": r["pred"],
                   "classify_label": r["classify_label"], "extraction": r["extraction"],
                   "reasoning": (r["reasoning"] or "")[:300], "error": r["error"]}
            fh.write(json.dumps(out, ensure_ascii=False) + "\n")
    (run_dir / "metrics.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    for metric in m["metrics_evaluated"]:
        stats = m["per_metric"][metric]
        write_confusion_csv(run_dir / f"confusion_{SLUG[metric]}.csv", stats["matrix"])
        save_confusion_png(run_dir / f"confusion_{SLUG[metric]}.png", metric, stats["matrix"], n)

    append_results_row(make_row(meta, m, f"runs_score/{meta['run_id']}"))

    o = m["overall"]
    print()
    print(f"run_id={meta['run_id']}  scorer={meta['scorer']}  model={MODEL}  n={n}")
    for metric in m["metrics_evaluated"]:
        s = m["per_metric"][metric]
        mae = "-" if s["mae"] is None else f"{s['mae']:.4f}"
        print(f"  {metric:<12} acc={s['accuracy']:.4f}  macroF1={s['macro_f1']:.4f}  "
              f"F1(0/1/2)={s['f1_per_class']['0']:.3f}/{s['f1_per_class']['1']:.3f}/{s['f1_per_class']['2']:.3f}  "
              f"MAE={mae}  errors={s['error_count']}")
    print(f"  overall: acc_mean={o['acc_mean']:.4f}  macro_F1_mean={o['macro_f1_mean']:.4f}  "
          f"MAE_mean={'-' if o['mae_mean'] is None else format(o['mae_mean'], '.4f')}  "
          f"full_match={'-' if o['full_match'] is None else format(o['full_match'], '.4f')}  "
          f"error_count={o['error_count']}")
    print()
    for metric in m["metrics_evaluated"]:
        print(matrix_text(metric, m["per_metric"][metric]["matrix"]))
        print()
    print(f"run dir: {run_dir}")
    print(f"csv:     {RESULTS_CSV}")


# ---------- main ----------

def main():
    args = parse_args()
    name, changes = resolve_name_changes(args)
    check_results_header()
    client = make_client()
    items = load_dataset(Path(args.data), args.limit)
    now = dt.datetime.now()
    run_id = f"{now:%Y%m%d-%H%M%S}_{sanitize(name)}"
    prompts = prompt_info(args.scorer)
    print(f"run_id={run_id}  scorer={args.scorer}  model={MODEL}  n={len(items)}  workers={args.workers}")

    records = run_parallel(client, items, args.scorer, args.workers)

    meta = {
        "name": name,
        "changes": changes,
        "date": now.strftime("%Y-%m-%d %H:%M:%S"),
        "run_id": run_id,
        "scorer": args.scorer,
        "model": MODEL,
        "data_file": str(Path(args.data).resolve()),
        "n": len(items),
        "prompt_hash": combined_hash(prompts),
        "prompt_hashes": prompts,
        "metrics_evaluated": BASELINE_METRICS if args.scorer == "baseline" else METRICS,
        "metrics_not_evaluated": [m for m in METRICS if args.scorer == "baseline" and m not in BASELINE_METRICS],
        "pipeline": ("llm_scoring.score_inquiry (문의 원문만)" if args.scorer == "baseline"
                     else ("llm_cls_v2.classify_inquiry -> llm_extract_v2.extract_info -> llm_scoring_v3.score_inquiry"
                           if args.scorer == "v3"
                           else "llm_cls_v2.classify_inquiry -> llm_extract_v2.extract_info -> llm_scoring_v2.score_inquiry")),
        "notes": run_meta_text({"scorer": args.scorer}, None),
    }
    finish_run(meta, records)


if __name__ == "__main__":
    main()
