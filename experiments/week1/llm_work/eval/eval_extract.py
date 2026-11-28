"""행사 제안 문의 정보 추출 평가 (인원, 예산, 장비, 일정).

입력 데이터: eval/extract_eval.jsonl  (한 줄에 {"id", "question", "answer": {"인원","예산","장비","일정"}, "difficulty"})
평가 대상:   llm_work/<module>.py 의 extract_info(client, inquiry)  (기본: llm_extract_v2)

채점 방식
- 필드별로 정답 "있음/없음"과 예측 "있음/없음"을 비교한다. 응답에서 "인원: ..." 줄이나 "인원은 ..." 문장을 값으로 본다.
- 예측이 "없음", "미정", "협의" 같은 표현이면 없음으로 본다.
- 값 정답 여부: 정답이 "없음"이면 예측도 없음이어야 한다. 값이 있으면 정답의 모든 핵심 토큰이 예측 값에 있어야 한다.
  숫자 표기는 맞춘다("두 명" = "2명", "1,200만" = "1200만").
- 지표: 필드 정확도(accuracy), 있음/없음 판정 F1(presence F1), 값까지 맞춘 엄격 F1(strict F1), 있음/없음 2x2 혼동 행렬.

실행 예
  venv/bin/python experiments/week1/llm_work/eval/eval_extract.py --name baseline --module llm_extract --changes "llm_extract.py 원본"
  venv/bin/python experiments/week1/llm_work/eval/eval_extract.py --rescore <실험 폴더 이름>   # API 호출 없이 저장된 응답을 다시 채점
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

DEFAULT_DATA = EVAL_DIR / "extract_eval.jsonl"
RESULTS_DIR = EVAL_DIR / "results"
RESULTS_CSV = RESULTS_DIR / "extract_results.csv"
RUNS_DIR = EVAL_DIR / "runs_extract"

FIELDS = ["인원", "예산", "장비", "일정"]
ABSENT_WORDS = [
    "없음", "없습니다", "없다", "없어", "미정", "협의", "정해지지", "정하지", "확정되지",
    "확인되지", "명시되지", "언급되지", "미기재", "있지 않", "적혀 있지", "나와 있지", "원문에 없",
    "없으며", "없고", "없는", "없이",
]
def _build_num_words() -> dict:
    """한글 수 표기를 숫자 문자열로 바꾸는 표를 만든다 (1~299, 고유어와 한자어). '열두'->'12', '서른두'->'32', '백이십'->'120'."""
    native_units = {"한": 1, "두": 2, "세": 3, "네": 4, "다섯": 5, "여섯": 6, "일곱": 7, "여덟": 8, "아홉": 9}
    native_tens = {"열": 10, "스물": 20, "서른": 30, "마흔": 40, "쉰": 50, "예순": 60, "일흔": 70, "여든": 80, "아흔": 90}
    sino = {"일": 1, "이": 2, "삼": 3, "사": 4, "오": 5, "육": 6, "칠": 7, "팔": 8, "구": 9}
    words = {}
    for w, v in {**native_units}.items():
        words[w] = str(v)
    for t, tv in native_tens.items():
        words[t] = str(tv)
        for u, uv in native_units.items():
            words[t + u] = str(tv + uv)
        # '스물한'(한), '서른세'(세) 처럼 관형형 형태
        words[t + "한"] = str(tv + 1)
    words["스무"] = "20"
    words["열한"] = "11"
    words["열두"] = "12"
    for h_word, h in [("", 1)] + [(k, v) for k, v in sino.items() if v > 1]:
        base = h * 100
        # 백/이백 + 십 단위 + 일 단위 (한자어)
        prefix = "백" if h == 1 else sino_name(h) + "백"
        words[prefix] = str(base)
        for tn, tv in [("십", 10), ("이십", 20), ("삼십", 30), ("사십", 40), ("오십", 50), ("육십", 60), ("칠십", 70), ("팔십", 80), ("구십", 90)]:
            words[prefix + tn] = str(base + tv)
            for un, uv in sino.items():
                words[prefix + tn + un] = str(base + tv + uv)
            if tn == "십":
                pass
        for un, uv in sino.items():
            words[prefix + un] = str(base + uv)
    return words

def sino_name(n: int) -> str:
    return {2: "이", 3: "삼", 4: "사", 5: "오", 6: "육", 7: "칠", 8: "팔", 9: "구"}[n]

NUM_WORDS = _build_num_words()
UNITS = "명|대|개|분|팀|벌|통|곳|병|인|세트|주|일|박|시간|달|가구|쌍|동|회차|장|부|권|판|석|점|명분|쪽|회"

RESULT_FIELDS = [
    "date", "time", "run_id", "name", "changes", "module", "prompt_sha", "n",
    "field_accuracy", "strict_f1", "presence_f1",
    "acc_인원", "acc_예산", "acc_장비", "acc_일정",
]
PRED_FIELDS = ["id", "difficulty", "question", "gold", "pred", "correct", "raw"]


# ---------- 값 읽기와 정규화 ----------

_NUM_PATTERNS = None

def _num_patterns():
    """수 표기 정규식을 한 번만 만든다 (긴 단어부터 맞춘다)."""
    global _NUM_PATTERNS
    if _NUM_PATTERNS is None:
        _NUM_PATTERNS = [
            (re.compile(rf"(?<![가-힣]){re.escape(word)}\s*(?=(?:{UNITS}))"), digit)
            for word, digit in sorted(NUM_WORDS.items(), key=lambda kv: -len(kv[0]))
        ]
    return _NUM_PATTERNS

def numfix(text: str) -> str:
    """숫자 표기 통일: '두 명' -> '2명', '세 분' -> '3명'. 공백은 그대로 둔다."""
    out = text
    for pat, digit in _num_patterns():
        out = pat.sub(digit, out)
    return re.sub(r"(\d)분", r"\1명", out)


def normalize(text: str) -> str:
    """비교용: 숫자 표기 통일, 쉼표와 공백 제거."""
    return numfix(text).replace(",", "").replace(" ", "")


def extract_value(text: str, field: str):
    """응답에서 필드 값을 읽는다. '인원: ...' 줄을 먼저 보고, 없으면 '인원은 ...' 문장을 본다."""
    for line in text.splitlines():
        m = re.search(rf"{field}\s*(?:\*\*)?\s*[:：]\s*(?:\*\*)?\s*(.+)", line)
        if m:
            return m.group(1).strip(" *-")
    m = re.search(rf"{field}\s*[은는이가]\s*([^\n.]+)", text)
    if m:
        return m.group(1).strip()
    return None


def sentences(value: str) -> list[str]:
    """값을 문장으로 나눈다. '근거: ...'와 괄호 설명, 인용문(큰따옴표 안 원문)은 없음 판정에서 뺀다.
    인용문에 든 숫자 때문에 '없음' 문장이 있음으로 바뀌지 않도록 한다."""
    head = re.split(r"근거|\(", value)[0]
    # 인용문에 숫자가 있었으면 숫자 자리표시(0)를 남겨서 '값이 있다'는 신호는 유지한다.
    head = re.sub(
        r'"[^"]*"|“[^”]*”',
        lambda m: " 인용문0 " if re.search(r"\d", m.group(0)) else " 인용문 ",
        head,
    )
    return [s.strip() for s in re.split(r"\.(?!\d)|;", head) if s.strip()]


def _clause_absent(clause: str) -> bool:
    """없음 표현이 있고 숫자가 없는 절을 없음 절로 본다. 숫자가 있으면 값이 함께 있는 절이다
    ('1인당 30,000원이며 총 금액은 없음'은 값이 있는 절이다)."""
    return any(w in clause for w in ABSENT_WORDS) and not re.search(r"\d", clause)


def _sentence_absent(sentence: str) -> bool:
    """문장의 쉼표 절이 모두 없음 절일 때 없음 문장이다. 숫자 사이의 쉼표(30,000)는 나누지 않는다."""
    parts = [p.strip() for p in re.split(r"(?<!\d),", sentence) if p.strip()]
    return all(_clause_absent(p) for p in parts)


def is_absent(value) -> bool:
    """없음 판정.
    - 모든 문장이 없음이면 없음이다.
    - 첫 문장이 없음이고 뒤 문장에 숫자가 없으면 없음이다 ('없음. 원문에 ... 적혀 있지 않습니다').
    - 첫 문장이 없음이어도 뒤 문장에 숫자 값이 있으면 있음이다 ('참가 아동 수는 명시되어 있지 않습니다. 조교는 5명이 필요합니다')."""
    if value is None:
        return True
    sents = sentences(value)
    if not sents:
        return True
    flags = [_sentence_absent(s) for s in sents]
    if all(flags):
        return True
    later_digit = any(re.search(r"\d", s) for s in sents[1:])
    return flags[0] and not later_digit


def to_numbers(text: str) -> set:
    """금액과 수량을 숫자로 바꾼다. '800만 원' -> 8000000, '8,000,000원' -> 8000000, '5천' -> 5000."""
    s = numfix(text).replace(",", "")
    values = set()
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(억|만|천)?", s):
        mult = {"억": 1e8, "만": 1e4, "천": 1e3}.get(m.group(2), 1)
        values.add(round(float(m.group(1)) * mult, 4))
    return values


def strip_evidence(value: str) -> str:
    """'(근거: "...")' 덩어리를 전부 뺀다. 여러 장비를 항목마다 근거와 함께 쓰면 첫 근거에서 자르지 않도록 한다."""
    # 근거 표기 두 가지: '(근거: "...")' 와 '("원문")'. 둘 다 괄호 덩어리째 뺀다.
    body = re.sub(r'\s*\(\s*(?:근거[^)]*|[^)]*["“][^)]*)\)', "", value)
    return re.sub(r"\s*근거\s*[:：].*$", "", body)


def value_ok(gold: str, value) -> bool:
    """정답이 없음이면 예측도 없음이어야 한다. 값이 있으면 정답의 숫자가 모두 값에 있어야 하고
    (금액은 단위를 풀어서 비교), 정답의 단어 토큰은 절반 이상 있어야 한다.
    예: 'VR 기기 6대' vs 'VR 헤드셋 6대'는 맞는 것으로 본다."""
    if gold == "없음":
        return is_absent(value)
    if is_absent(value):
        return False
    body = re.split(r"근거|\(", strip_evidence(value))[0]
    tokens = numfix(gold).split()
    gold_numbers = [t for t in tokens if re.search(r"\d", t)]
    words = [normalize(t) for t in tokens if not re.search(r"\d", t)]
    if gold_numbers:
        needed = set().union(*(to_numbers(t) for t in gold_numbers))
        if not needed <= to_numbers(body):
            return False
    if not words:
        return True
    v = normalize(body)
    return sum(w in v for w in words) / len(words) >= 0.5


def score_response(text: str, gold: dict) -> dict:
    """필드별 예측 값과 정답 여부를 돌려준다."""
    pred, correct = {}, {}
    for field in FIELDS:
        value = extract_value(text, field)
        pred[field] = "없음" if is_absent(value) else value
        correct[field] = int(value_ok(gold[field], value))
    return {"pred": pred, "correct": correct}


# ---------- 실행 ----------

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
            for field in FIELDS:
                if field not in row["answer"]:
                    raise ValueError(f"{path.name} {line_no}행에 정답 필드 '{field}'가 없습니다.")
            rows.append(row)
    return rows


def predict_one(client, module, item: dict) -> dict:
    raw = module.extract_info(client, item["question"])
    scored = score_response(raw, item["answer"])
    return {
        "id": item["id"],
        "difficulty": item.get("difficulty", ""),
        "question": item["question"],
        "gold": item["answer"],
        "pred": scored["pred"],
        "correct": scored["correct"],
        "raw": raw,
    }


def run_predictions(items: list[dict], module, workers: int) -> list[dict]:
    client = anthropic.Anthropic(api_key=os.getenv("CLAUDE_API_KEY"))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(lambda it: tracked_predict(predict_one, client, module, it, RUN_EFFORT), items))


# ---------- 지표 ----------

def _f1(tp: int, fp: int, fn: int) -> float:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def compute_metrics(rows: list[dict]) -> dict:
    n = len(rows)
    total = n * len(FIELDS)
    correct_total = sum(sum(r["correct"].values()) for r in rows)

    field_acc = {f: sum(r["correct"][f] for r in rows) / n if n else 0.0 for f in FIELDS}

    # 있음/없음 판정 (필드 단위, 전체 합산)
    matrix = {"있음": {"있음": 0, "없음": 0}, "없음": {"있음": 0, "없음": 0}}
    p_tp = p_fp = p_fn = 0
    s_tp = s_fp = s_fn = 0
    for r in rows:
        for f in FIELDS:
            gold_pos = r["gold"][f] != "없음"
            pred_pos = r["pred"][f] != "없음"
            matrix["있음" if gold_pos else "없음"]["있음" if pred_pos else "없음"] += 1
            if gold_pos and pred_pos:
                p_tp += 1
            elif pred_pos:
                p_fp += 1
            elif gold_pos:
                p_fn += 1
            # 엄격: 있음이고 값까지 맞은 것만 맞춘 것으로 본다. 없음 정답은 없음으로 맞혀야 한다.
            strict_hit = bool(r["correct"][f]) and gold_pos
            if strict_hit:
                s_tp += 1
            if pred_pos:
                s_fp += 0 if strict_hit else 1
            if gold_pos and not strict_hit:
                s_fn += 1

    return {
        "n": n,
        "field_accuracy": correct_total / total if total else 0.0,
        "presence_f1": _f1(p_tp, p_fp, p_fn),
        "strict_f1": _f1(s_tp, s_fp, s_fn),
        "field_accuracy_by_field": field_acc,
        "matrix": matrix,
    }


# ---------- 저장 ----------

def write_predictions(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=PRED_FIELDS)
        writer.writeheader()
        for r in rows:
            writer.writerow({
                "id": r["id"],
                "difficulty": r["difficulty"],
                "question": r["question"],
                "gold": json.dumps(r["gold"], ensure_ascii=False),
                "pred": json.dumps(r["pred"], ensure_ascii=False),
                "correct": json.dumps(r["correct"], ensure_ascii=False),
                "raw": r["raw"],
            })


def read_predictions(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append({
                "id": r["id"],
                "difficulty": r["difficulty"],
                "question": r["question"],
                "gold": json.loads(r["gold"]),
                "raw": r["raw"],
            })
    return rows


def write_matrix_csv(path: Path, metrics: dict) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["정답\\예측", "있음", "없음"])
        for gold in ("있음", "없음"):
            writer.writerow([gold, metrics["matrix"][gold]["있음"], metrics["matrix"][gold]["없음"]])


def write_matrix_png(path: Path, metrics: dict, title: str) -> bool:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return False
    from eval_cls import _korean_font  # 같은 폴더의 글꼴 선택 함수 재사용

    font = _korean_font()
    labels = ["있음", "없음"]
    grid = [[metrics["matrix"][g][p] for p in labels] for g in labels]
    fig, ax = plt.subplots(figsize=(4.8, 4.2))
    im = ax.imshow(grid, cmap="Blues")
    ax.set_xticks(range(2))
    ax.set_yticks(range(2))
    ax.set_xticklabels(labels, fontproperties=font)
    ax.set_yticklabels(labels, fontproperties=font)
    ax.set_xlabel("예측", fontproperties=font)
    ax.set_ylabel("정답", fontproperties=font)
    ax.set_title(title, fontproperties=font, fontsize=10)
    top = max(max(row) for row in grid) or 1
    for i, row in enumerate(grid):
        for j, value in enumerate(row):
            ax.text(j, i, str(value), ha="center", va="center", fontsize=13,
                    color="white" if value > top / 2 else "black")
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


def summary_row(now, run_id, name, changes, module, prompt_sha, metrics) -> dict:
    by_field = metrics["field_accuracy_by_field"]
    return {
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M:%S"),
        "run_id": run_id,
        "name": name,
        "changes": changes,
        "module": module,
        "prompt_sha": prompt_sha,
        "n": metrics["n"],
        "field_accuracy": f"{metrics['field_accuracy']:.4f}",
        "strict_f1": f"{metrics['strict_f1']:.4f}",
        "presence_f1": f"{metrics['presence_f1']:.4f}",
        "acc_인원": f"{by_field['인원']:.4f}",
        "acc_예산": f"{by_field['예산']:.4f}",
        "acc_장비": f"{by_field['장비']:.4f}",
        "acc_일정": f"{by_field['일정']:.4f}",
    }


def save_run(run_dir: Path, name: str, rows: list[dict], metrics: dict, meta: dict) -> bool:
    write_predictions(run_dir / "predictions.csv", rows)
    write_matrix_csv(run_dir / "confusion_matrix.csv", metrics)
    png_ok = write_matrix_png(
        run_dir / "confusion_matrix.png",
        metrics,
        f"{name} · acc {metrics['field_accuracy']:.3f} · strict F1 {metrics['strict_f1']:.3f}",
    )
    (run_dir / "run_meta.json").write_text(
        json.dumps({**meta, "metrics": {k: metrics[k] for k in (
            "n", "field_accuracy", "presence_f1", "strict_f1", "field_accuracy_by_field", "matrix")}},
            ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return png_ok


def rescore_run(run_dir: Path, note: str, data_path: Path = DEFAULT_DATA) -> None:
    """API를 다시 부르지 않고 저장된 원문 응답을 현재 데이터(정답 포함)와 채점 규칙으로 다시 채점한다.

    정답은 실행 당시 저장값이 아니라 data_path의 현재 answer를 쓴다. 정답을 고친 뒤 재채점이 반영되도록 하기 위함이다.
    """
    meta = json.loads((run_dir / "run_meta.json").read_text(encoding="utf-8"))
    old_rows = read_predictions(run_dir / "predictions.csv")
    current_gold = {item["id"]: item["answer"] for item in load_dataset(data_path)}
    rows = []
    for r in old_rows:
        gold = current_gold.get(r["id"], r["gold"])
        scored = score_response(r["raw"], gold)
        rows.append({**r, "gold": gold, "pred": scored["pred"], "correct": scored["correct"]})
    metrics = compute_metrics(rows)

    out_dir = run_dir / "rescored"
    out_dir.mkdir(exist_ok=True)
    now = dt.datetime.now()
    name = f"{meta['name']}-rescored"
    save_run(out_dir, name, rows, metrics, {
        "source_run": run_dir.name,
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M:%S"),
        "name": name,
        "changes": note,
        "module": meta["module"],
        "prompt_sha": meta["prompt_sha"],
        "accuracy_before": meta["metrics"]["field_accuracy"],
    })
    append_summary(summary_row(now, f"{run_dir.name}_rescored", name, note, meta["module"],
                               meta["prompt_sha"], metrics))
    print(f"[재채점] {run_dir.name}: 필드 정확도 {meta['metrics']['field_accuracy']:.4f} → {metrics['field_accuracy']:.4f}, "
          f"strict F1 {metrics['strict_f1']:.4f}")


# ---------- main ----------

def ask(prompt: str, default: str = "") -> str:
    if not sys.stdin.isatty():
        return default
    return input(prompt).strip() or default


def main() -> None:
    parser = argparse.ArgumentParser(description="행사 제안 정보 추출 평가 (정확도, F1, 혼동 행렬)")
    parser.add_argument("--name", default=None, help="실험 이름. 예: baseline, v2")
    parser.add_argument("--changes", default=None, help="이번 실험에서 바뀐 점")
    parser.add_argument("--module", default="llm_extract_v2", help="평가할 추출 모듈 이름 (llm_work 안)")
    parser.add_argument("--data", default=str(DEFAULT_DATA), help="평가 데이터 jsonl 경로")
    parser.add_argument("--limit", type=int, default=None, help="앞에서 N개만 평가")
    parser.add_argument("--workers", type=int, default=5, help="동시 API 호출 수")
    parser.add_argument("--rescore", default=None, metavar="RUN_ID", help="기존 실험을 API 없이 다시 채점")
    parser.add_argument("--effort", type=str, default=None, help="output_config.effort: low, medium, high 등. 비우면 기본값")
    args = parser.parse_args()
    global RUN_EFFORT
    RUN_EFFORT = args.effort

    if args.rescore:
        rescore_run(RUNS_DIR / args.rescore, "정답·채점 규칙 반영 재채점, API 재호출 없음", Path(args.data))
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
                f"{metrics['field_accuracy']:.4f}", perf, changes)

    png_ok = save_run(run_dir, name, rows, metrics, {
        "run_id": run_id,
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M:%S"),
        "name": name,
        "changes": changes,
        "module": args.module,
        "prompt_sha": prompt_sha,
        "data": Path(args.data).name,
    })
    append_summary(summary_row(now, run_id, name, changes, args.module, prompt_sha, metrics))

    print(f"필드 정확도 {metrics['field_accuracy']:.4f} · 있음/없음 F1 {metrics['presence_f1']:.4f} · strict F1 {metrics['strict_f1']:.4f}")
    for f in FIELDS:
        print(f"  {f}: 정확도 {metrics['field_accuracy_by_field'][f]:.4f}")
    print(f"결과: {RESULTS_CSV}")
    print(f"실험 폴더: {run_dir}")
    if not png_ok:
        print("matplotlib이 없어 혼동 행렬 이미지는 만들지 못했습니다. confusion_matrix.csv를 확인하세요.")


if __name__ == "__main__":
    main()
