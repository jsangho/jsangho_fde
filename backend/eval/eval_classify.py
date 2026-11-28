#!/usr/bin/env python3
"""IT 문의 분류(CLASSIFY_SYSTEM) 평가 스크립트.

사용 예:
  /home/sangho/fde/venv/bin/python it_web/eval/eval_classify.py --limit 5 --name smoke --changes "smoke test"
  /home/sangho/fde/venv/bin/python it_web/eval/eval_classify.py --name baseline --changes "초기 기준 실험"

산출물:
  runs/<run_id>/run.json              실행 메타데이터 (name, changes, 모델, 데이터 등)
  runs/<run_id>/predictions.jsonl     문항별 예측 결과
  runs/<run_id>/metrics.json          전체 지표
  runs/<run_id>/confusion_matrix.csv  혼동 행렬 (행=정답, 열=예측)
  runs/<run_id>/confusion_matrix.png  혼동 행렬 그림 (영문 축 라벨)
  results/results.csv                 실행마다 한 행씩 추가되는 누적 로그 (append-only)
"""

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import re
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import anthropic
import matplotlib

matplotlib.use("Agg")  # 디스플레이 없이 그림 파일만 저장
import matplotlib.pyplot as plt  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

EVAL_DIR = Path(__file__).resolve().parent
IT_WEB_DIR = EVAL_DIR.parent
PROJECT_DIR = IT_WEB_DIR.parent
sys.path.insert(0, str(IT_WEB_DIR))
from apps.event_desk.adapters.outbound.repositories.llm import prompts as P  # noqa: E402  (CLASSIFY_SYSTEM은 수정 없이 그대로 사용)
LLM_DIR = PROJECT_DIR / "experiments" / "week1" / "llm"
sys.path.insert(0, str(LLM_DIR))  # 실험 대상 llm_cls.py, llm_cls_v2.py 를 가져오기 위함
import llm_cls as V1  # noqa: E402
import llm_cls_v2 as V2  # noqa: E402
import llm_cls_v3 as V3  # noqa: E402
import llm_cls_v4 as V4  # noqa: E402

load_dotenv(PROJECT_DIR / ".env")

MODEL = "claude-haiku-5-5"  # 프로젝트 규칙: 이 모델만 사용
MAX_TOKENS = 2048
DEFAULT_DATA = EVAL_DIR / "classify_eval.jsonl"
RESULTS_DIR = EVAL_DIR / "results"
RESULTS_CSV = RESULTS_DIR / "results.csv"
RUNS_DIR = EVAL_DIR / "runs"

CATEGORIES = ["장애", "권한", "사용법", "기타"]  # 모델이 낼 수 있는 4개 라벨
EMPTY = "빈값"  # <answer></answer> (빈 답) 을 뜻하는 정답/예측 라벨
INVALID = "오류"  # 잘못된 출력, 또는 API 예외
LABELS = CATEGORIES + [EMPTY]  # 정답 클래스 5개 (macro F1 대상)
PRED_COLUMNS = LABELS + [INVALID]  # 혼동 행렬 열 순서
EN_LABELS = {"장애": "Fault", "권한": "Access", "사용법": "HowTo", "기타": "Other",
             "빈값": "Empty", "오류": "Error"}  # PNG용 영문 라벨
HARD = "어려움"
REASONING_MAX = 300

CLASSIFIER_CHOICES = ["current", "v1", "v2", "v3", "v4"]  # current: prompts.py, v1: llm_cls.py, v2: llm_cls_v2.py, v3/v4: llm_cls_v3.py, llm_cls_v4.py


def prompt_hash_of(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]

CSV_COLUMNS = (["date", "run_id", "name", "changes", "model", "prompt_hash", "data_file",
                "n", "accuracy", "macro_f1"]
               + [f"f1_{label}" for label in LABELS]
               + ["hard_accuracy", "error_count", "run_dir"])


class FatalAPIError(Exception):
    """인증/모델 오류처럼 계속 진행하면 안 되는 API 오류. 실행을 중단한다."""


# ---------- 입력 ----------

def parse_args():
    ap = argparse.ArgumentParser(description="IT 문의 분류 평가")
    ap.add_argument("--data", default=str(DEFAULT_DATA), help="평가 데이터 jsonl 경로")
    ap.add_argument("--limit", type=int, default=None, help="앞에서부터 N개만 평가 (스모크 테스트용)")
    ap.add_argument("--workers", type=int, default=5, help="동시 API 호출 수 (기본 5)")
    ap.add_argument("--name", default=None, help="실험 이름 (예: baseline)")
    ap.add_argument("--changes", default=None, help="직전 실행 이후 바뀐 점 설명")
    ap.add_argument("--classifier", choices=CLASSIFIER_CHOICES, default="current",
                    help="평가할 분류기: current(prompts.py), v1(llm_cls.py), v2(llm_cls_v2.py)")
    args = ap.parse_args()
    if args.workers < 1:
        ap.error("--workers는 1 이상이어야 합니다.")
    if args.limit is not None and args.limit < 1:
        ap.error("--limit은 1 이상이어야 합니다.")
    return args


def resolve_name_changes(args):
    """--name, --changes 가 없으면 TTY에서는 입력받고, 아니면 기본값을 쓴다."""
    interactive = sys.stdin.isatty()
    name, changes = args.name, args.changes
    if name is None and interactive:
        name = input("실험 이름 (예: baseline): ").strip()
    if changes is None and interactive:
        changes = input("직전 실행 이후 바뀐 점: ").strip()
    if name is None or not name.strip():
        if name is None or not interactive:
            print("[경고] 실험 이름이 없어 'run'을 사용합니다.", file=sys.stderr)
        name = "run"
    if changes is None or not changes.strip():
        if changes is None or not interactive:
            print("[경고] 변경 설명이 없어 '(none)'을 사용합니다.", file=sys.stderr)
        changes = "(none)"
    return name.strip(), changes.strip()


def load_dataset(path, limit):
    """jsonl을 읽는다. difficulty / note 는 없어도 된다. 형식이 틀리면 줄 번호와 함께 중단."""
    items = []
    with open(path, encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as e:
                raise SystemExit(f"{path}:{lineno} JSON 파싱 실패: {e}")
            for key in ("id", "question", "answer"):
                if not isinstance(row.get(key), str) or not row[key].strip():
                    raise SystemExit(f"{path}:{lineno} 필드 '{key}'가 없거나 비어 있습니다.")
            if row["answer"] not in LABELS:
                raise SystemExit(f"{path}:{lineno} 정답 '{row['answer']}'은 허용되지 않는 라벨입니다.")
            items.append({
                "id": row["id"],
                "question": row["question"],
                "gold": row["answer"],
                "difficulty": row.get("difficulty"),  # 없으면 None
            })
    if limit is not None:
        items = items[:limit]
    if not items:
        raise SystemExit(f"{path}에 평가할 항목이 없습니다.")
    return items


# ---------- 예측 ----------

def classify_one(client, question, clf):
    """모델 호출 한 번. 응답의 text 블록만 이어 붙인다 (thinking 블록은 건너뜀)."""
    resp = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=[{"type": "text", "text": clf.system, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": clf.build_user(question)}],
    )
    return "".join(b.text for b in resp.content if getattr(b, "type", None) == "text")


def parse_output(text):
    """모델 출력 -> (label, reasoning, raw_answer).

    - <answer></answer> 가 비어 있으면 빈값
    - 4개 범주 중 하나면 그 라벨
    - 그 밖의 값(예: '빈값' 글자 자체), 또는 <answer> 태그 자체가 없으면 오류
    """
    m_ans = re.search(r"<answer>(.*?)</answer>", text, re.DOTALL)
    m_rea = re.search(r"<reasoning>(.*?)</reasoning>", text, re.DOTALL)
    reasoning = (m_rea.group(1).strip() if m_rea else "")[:REASONING_MAX]
    if m_ans is None:
        return INVALID, reasoning, None
    raw = m_ans.group(1).strip()
    if raw == "":
        label = EMPTY
    elif raw in CATEGORIES:
        label = raw
    else:
        label = INVALID
    return label, reasoning, raw


class Classifier:
    """실험 대상 하나: 시스템 프롬프트, 사용자 메시지 구성 방식, 응답 파싱 방식."""

    def __init__(self, key, system, build_user, parse, desc):
        self.key, self.system, self.build_user, self.parse, self.desc = key, system, build_user, parse, desc


def parse_free_text(text):
    """자연어 응답(llm_cls.py)에서 가장 먼저 나온 범주명을 라벨로 쓴다. 범주명이 없으면 오류.
    llm_cls.py 프롬프트에는 빈값 선택지가 없으므로 빈값은 나오지 않는다."""
    hits = [(text.find(c), c) for c in CATEGORIES if c in text]
    reasoning = text.strip()[:REASONING_MAX]
    if not hits:
        return INVALID, reasoning, None
    return min(hits)[1], reasoning, None


def get_classifier(key):
    if key == "current":
        return Classifier(key, P.CLASSIFY_SYSTEM, lambda q: f"[문의]\n{q}", parse_output,
                          "prompts.py CLASSIFY_SYSTEM + [문의] 래퍼 (기존 기준)")
    if key == "v1":
        return Classifier(key, V1.SYSTEM_PROMPT, lambda q: q, parse_free_text,
                          "llm_cls.py 원본 프롬프트, 질문 원문 그대로, 자연어 응답에서 범주명 추출")
    if key == "v2":
        return Classifier(key, V2.SYSTEM_PROMPT, lambda q: q, parse_output,
                          "llm_cls_v2.py 원본 프롬프트, 질문 원문 그대로, 태그 파싱")
    if key == "v3":
        return Classifier(key, V3.SYSTEM_PROMPT, lambda q: q, parse_output,
                          "llm_cls_v3.py 완화 프롬프트 (빈값 축소, 기타 범위 확대), 질문 원문 그대로, 태그 파싱")
    if key == "v4":
        return Classifier(key, V4.SYSTEM_PROMPT, lambda q: q, parse_output,
                          "llm_cls_v4.py v3 개선판 (권한 단서 규칙과 예시, 기능 요청은 기타, 두 태그 필수), 질문 원문 그대로")
    raise SystemExit(f"알 수 없는 분류기: {key}")


def predict_item(client, item, api_key, clf):
    rec = {"id": item["id"], "question": item["question"], "gold": item["gold"],
           "pred": None, "correct": False, "difficulty": item["difficulty"],
           "reasoning": "", "error": None, "answer_raw": None}
    try:
        text = classify_one(client, item["question"], clf)
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError,
            anthropic.NotFoundError) as e:
        raise FatalAPIError(f"{type(e).__name__}: {e}") from e
    except anthropic.BadRequestError as e:
        if "model" in str(e).lower():  # 모델 ID 관련 오류는 중단
            raise FatalAPIError(f"{type(e).__name__}: {e}") from e
        rec["pred"], rec["error"] = INVALID, f"{type(e).__name__}: {e}"
        return rec
    except Exception as e:  # 재시도 없이 오류로 기록
        msg = str(e)
        if api_key:
            msg = msg.replace(api_key, "***")  # 키가 메시지에 섞여도 기록하지 않는다
        rec["pred"], rec["error"] = INVALID, f"{type(e).__name__}: {msg}"
        return rec
    label, reasoning, raw = clf.parse(text)
    rec["pred"] = label
    rec["correct"] = label == item["gold"]
    rec["reasoning"] = reasoning
    rec["answer_raw"] = raw
    return rec


def run_all(client, items, workers, api_key, clf):
    """ThreadPoolExecutor로 문항별 호출. 결과는 입력 순서를 유지한다."""
    results = [None] * len(items)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {ex.submit(predict_item, client, item, api_key, clf): i for i, item in enumerate(items)}
        try:
            done = 0
            for fut in as_completed(futures):
                results[futures[fut]] = fut.result()  # FatalAPIError 는 여기서 다시 올라온다
                done += 1
                if done % 10 == 0 or done == len(items):
                    print(f"  진행: {done}/{len(items)}", file=sys.stderr)
        except FatalAPIError:
            ex.shutdown(wait=False, cancel_futures=True)
            raise
    return results


# ---------- 지표 ----------

def compute_metrics(records):
    """precision / recall / F1 을 직접 계산한다 (sklearn 미사용).

    - 정답 클래스 5개(장애, 권한, 사용법, 기타, 빈값)에 대해 macro F1 = 5개 F1의 평균.
    - 데이터에 정답이 하나도 없는 클래스도 5개 평균에 포함되며, support=0 이므로
      recall=0, precision=0 (예측이 있어도 TP가 없음), F1=0 으로 계산한다.
    - precision 분모가 0이면 0으로 둔다. precision+recall 이 0이면 F1 = 0.
    - 오류 예측(잘못된 출력, API 실패)은 어떤 클래스의 TP도 아니므로 항상 오답이다.
      정답 측 support 에는 포함되고, 예측 측 어떤 클래스에도 들어가지 않는다.
    """
    n = len(records)
    correct = sum(1 for r in records if r["correct"])
    per_class = {}
    for c in LABELS:
        tp = sum(1 for r in records if r["gold"] == c and r["pred"] == c)
        pred_n = sum(1 for r in records if r["pred"] == c)
        support = sum(1 for r in records if r["gold"] == c)
        precision = tp / pred_n if pred_n else 0.0
        recall = tp / support if support else 0.0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
        per_class[c] = {"precision": precision, "recall": recall, "f1": f1, "support": support}
    macro_f1 = sum(per_class[c]["f1"] for c in LABELS) / len(LABELS)
    hard = [r for r in records if r.get("difficulty") == HARD]
    hard_accuracy = (sum(1 for r in hard if r["correct"]) / len(hard)) if hard else None
    api_errors = sum(1 for r in records if r["error"] is not None)
    invalid = sum(1 for r in records if r["pred"] == INVALID and r["error"] is None)
    return {
        "n": n,
        "accuracy": correct / n if n else 0.0,
        "macro_f1": macro_f1,
        "per_class": per_class,
        "hard_n": len(hard),
        "hard_accuracy": hard_accuracy,
        "error_count": sum(1 for r in records if r["pred"] == INVALID),  # 오류 예측 전체
        "api_error_count": api_errors,
        "invalid_count": invalid,
    }


def confusion_matrix(records):
    """행 = 정답(LABELS), 열 = 예측(PRED_COLUMNS)."""
    m = {g: {p: 0 for p in PRED_COLUMNS} for g in LABELS}
    for r in records:
        m[r["gold"]][r["pred"]] += 1
    # 검증: 행 합 = 클래스별 support, 전체 합 = n
    for g in LABELS:
        support = sum(1 for r in records if r["gold"] == g)
        assert sum(m[g].values()) == support, f"행 합 불일치: {g}"
    assert sum(sum(row.values()) for row in m.values()) == len(records), "전체 합 != n"
    return m


# ---------- 출력 파일 ----------

def write_predictions(path, records):
    with open(path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def write_confusion_csv(path, matrix):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["gold\\pred"] + PRED_COLUMNS)
        for g in LABELS:
            w.writerow([g] + [matrix[g][p] for p in PRED_COLUMNS])


def plot_confusion(path, matrix, run_name, accuracy, macro_f1):
    """영문 축 라벨 + 셀에 개수 표시. 실험 이름에 한글이 있으면 폰트에 따라 깨질 수 있다."""
    data = [[matrix[g][p] for p in PRED_COLUMNS] for g in LABELS]
    fig, ax = plt.subplots(figsize=(8, 6.5))
    im = ax.imshow(data, cmap="Blues")
    ax.set_xticks(range(len(PRED_COLUMNS)))
    ax.set_xticklabels([EN_LABELS[p] for p in PRED_COLUMNS])
    ax.set_yticks(range(len(LABELS)))
    ax.set_yticklabels([EN_LABELS[g] for g in LABELS])
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Gold")
    ax.set_title(f"{run_name}  |  accuracy={accuracy:.3f}  macro F1={macro_f1:.3f}")
    vmax = max(max(row) for row in data) or 1
    for i, row in enumerate(data):
        for j, v in enumerate(row):
            ax.text(j, i, str(v), ha="center", va="center",
                    color="white" if v > vmax / 2 else "black", fontsize=11)
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---------- results.csv ----------

def check_results_header():
    """실행 전에 헤더를 확인한다. 스키마가 다르면 덮어쓰지 않고 중단."""
    if not RESULTS_CSV.exists() or RESULTS_CSV.stat().st_size == 0:
        return
    with open(RESULTS_CSV, newline="", encoding="utf-8") as f:
        header = next(csv.reader(f), [])
    if header != CSV_COLUMNS:
        raise SystemExit(
            f"[중단] {RESULTS_CSV} 헤더가 현재 스키마와 다릅니다.\n"
            f"  파일 헤더: {header}\n  현재 스키마: {CSV_COLUMNS}\n"
            "  기존 파일을 자동으로 덮어쓰지 않습니다. 파일을 옮기거나 스키마를 맞춘 뒤 다시 실행하세요."
        )


def append_results_row(row):
    """한 행 추가 후 flush + fsync. 헤더는 파일이 비어 있을 때만 쓴다."""
    RESULTS_DIR.mkdir(exist_ok=True)
    new_file = not RESULTS_CSV.exists() or RESULTS_CSV.stat().st_size == 0
    with open(RESULTS_CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        if new_file:
            w.writeheader()
        w.writerow(row)
        f.flush()
        os.fsync(f.fileno())
    with open(RESULTS_CSV, newline="", encoding="utf-8") as f:
        return sum(1 for _ in csv.reader(f)) - 1  # 데이터 행 번호 (1부터)


def sanitize(name):
    return re.sub(r"[^0-9A-Za-z가-힣_-]+", "-", name).strip("-") or "run"


def display_width(s):
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in s)


def pad(s, width):
    return s + " " * (width - display_width(s))


def format_confusion_text(matrix):
    col_w = max(display_width(p) for p in PRED_COLUMNS + ["gold\\pred"]) + 2
    first_w = max(display_width(g) for g in LABELS + ["gold\\pred"]) + 2
    lines = [pad("gold\\pred", first_w) + "".join(pad(p, col_w) for p in PRED_COLUMNS)]
    for g in LABELS:
        lines.append(pad(g, first_w) + "".join(pad(str(matrix[g][p]), col_w) for p in PRED_COLUMNS))
    return "\n".join(lines)


# ---------- main ----------

def main():
    args = parse_args()
    name, changes = resolve_name_changes(args)
    clf = get_classifier(args.classifier)
    prompt_hash = prompt_hash_of(clf.system)
    check_results_header()  # API 호출 전에 CSV 스키마를 확인한다

    api_key = os.getenv("CLAUDE_API_KEY")
    if not api_key:
        raise SystemExit("CLAUDE_API_KEY가 .env에 설정되어 있지 않습니다.")
    # max_retries=0: SDK 자동 재시도를 끄고, 실패는 오류로 기록한다
    client = anthropic.Anthropic(api_key=api_key, max_retries=0)

    items = load_dataset(Path(args.data), args.limit)
    now = dt.datetime.now()
    run_id = f"{now:%Y%m%d-%H%M%S}_{sanitize(name)}"
    run_dir = RUNS_DIR / run_id
    print(f"run_id={run_id}  model={MODEL}  classifier={clf.key}  n={len(items)}  workers={args.workers}")

    try:
        results = run_all(client, items, args.workers, api_key, clf)
    except FatalAPIError as e:
        print(f"[중단] 인증/모델 오류라 실행을 멈춥니다: {e}", file=sys.stderr)
        print("결과를 저장하지 않았습니다. 설정을 확인한 뒤 다시 실행하세요.", file=sys.stderr)
        sys.exit(1)

    m = compute_metrics(results)
    matrix = confusion_matrix(results)

    run_dir.mkdir(parents=True, exist_ok=False)
    data_path = str(Path(args.data).resolve())
    run_meta = {"run_id": run_id, "date": now.strftime("%Y-%m-%d %H:%M:%S"), "name": name,
                "changes": changes, "model": MODEL, "prompt_hash": prompt_hash,
                "data_file": data_path, "limit": args.limit, "workers": args.workers,
                "classifier": clf.key, "classifier_desc": clf.desc}
    with open(run_dir / "run.json", "w", encoding="utf-8") as f:
        json.dump(run_meta, f, ensure_ascii=False, indent=2)
    write_predictions(run_dir / "predictions.jsonl", results)
    metrics_out = {
        "accuracy": m["accuracy"], "macro_f1": m["macro_f1"], "per_class": m["per_class"],
        "hard_accuracy": m["hard_accuracy"], "hard_n": m["hard_n"], "error_count": m["error_count"],
        "api_error_count": m["api_error_count"], "invalid_count": m["invalid_count"],
        "n": m["n"], "prompt_hash": prompt_hash,
    }
    with open(run_dir / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics_out, f, ensure_ascii=False, indent=2)
    write_confusion_csv(run_dir / "confusion_matrix.csv", matrix)
    plot_confusion(run_dir / "confusion_matrix.png", matrix, name, m["accuracy"], m["macro_f1"])

    rel_run_dir = f"runs/{run_id}"
    row = {
        "date": run_meta["date"], "run_id": run_id, "name": name, "changes": changes,
        "model": MODEL, "prompt_hash": prompt_hash, "data_file": data_path, "n": m["n"],
        "accuracy": f"{m['accuracy']:.4f}", "macro_f1": f"{m['macro_f1']:.4f}",
        "hard_accuracy": "" if m["hard_accuracy"] is None else f"{m['hard_accuracy']:.4f}",
        "error_count": m["error_count"], "run_dir": rel_run_dir,
    }
    for c in LABELS:
        row[f"f1_{c}"] = f"{m['per_class'][c]['f1']:.4f}"
    row_no = append_results_row(row)

    # 요약 출력
    hard_txt = "-" if m["hard_accuracy"] is None else f"{m['hard_accuracy']:.4f} (n={m['hard_n']})"
    print()
    print(f"n={m['n']}  accuracy={m['accuracy']:.4f}  macro_F1={m['macro_f1']:.4f}")
    print(f"hard_accuracy={hard_txt}  error_count={m['error_count']} "
          f"(API 오류 {m['api_error_count']}, 잘못된 출력 {m['invalid_count']})")
    print("per-class:")
    for c in LABELS:
        pc = m["per_class"][c]
        print(f"  {pad(c, 6)} P={pc['precision']:.4f}  R={pc['recall']:.4f}  "
              f"F1={pc['f1']:.4f}  support={pc['support']}")
    print(f"run dir: {run_dir}")
    print(f"csv:     {RESULTS_CSV} (row {row_no})")
    print()
    print("Confusion matrix (rows=gold, cols=pred):")
    print(format_confusion_text(matrix))


if __name__ == "__main__":
    main()
