#!/usr/bin/env python3
"""정보 추출(자산 ID, OS, 증상) 평가: 필드별 분류형 지표, 혼동행렬, CSV 누적 로그.

사용 예:
  /home/sangho/fde/venv/bin/python it_web/eval/eval_extract_metrics.py --extractor v1 --name extract_v1_metrics --changes "..."
  /home/sangho/fde/venv/bin/python it_web/eval/eval_extract_metrics.py --extractor v2 --limit 5 --name smoke --changes "..."
  /home/sangho/fde/venv/bin/python it_web/eval/eval_extract_metrics.py --rescore RUN_ID [--no-judge]   (추출기 재호출 없음)

추출기 (실험 대상 원본을 import해서 그대로 쓴다)
  v1: llm_extract.SYSTEM_PROMPT, 문의 원문만 입력, max_tokens 1024, 자연어 답.
  v2: llm_cls_v2.classify_inquiry로 사전 분류 후 llm_extract_v2.EXTRACT_SYSTEM_PROMPT,
      입력은 "[사전 분류] ...\\n[문의] ...", max_tokens 2048. <reasoning> 블록은 판단에서 뺀다.

필드 판정 (필드마다 정답/오답/환각/누락 중 하나)
  asset_id: 정답 있으면 정답 ID가 텍스트에 있으면 정답, 다른 자산 ID 토큰만 있으면 오답, 없으면 누락.
            정답 없으면 자산 ID 토큰이 없을 때 정답, 있으면 환각.
  os:       같은 구조. 정답 별칭 중 하나라도 있으면 정답. OS 키워드 판단은 eval_extract.OS_WORDS.
  symptom:  정답 있으면 Haiku 심판이 의미를 비교 (단어가 아니라 의미). 예측 증상이 없거나 "없음"이면 누락.
            정답 없으면 심판이 "증상 없음"이라고 판단하면 정답, 증상을 말하면 환각.
            --no-judge면 키워드 포함 여부로 대신 판단한다 (의미 비교 아님).

지표 (positive = 정답)
  (수정판) 정보 추출 F1: TP = 값이 있어야 할 때 정답, FP = 오답 + 환각, FN = 값이 있어야 할 때 오답 + 누락.
  정답 없음인데 없다고 한 행은 F1에서 제외한다. precision = TP/(TP+FP), recall = TP/(TP+FN).
  accuracy는 정답 행을 포함한 전체 정답률이다. 정의가 불분명하면 field_metrics() 주석을 먼저 확인할 것.

산출물
  runs_extract_metrics/<run_id>/ : run.json, predictions.jsonl, metrics.json,
                                   confusion_{asset_id,os,symptom}.csv, confusion_{...}.png
  results/results_extract_metrics.csv : 누적 로그 (append-only, 헤더가 다르면 중단)
"""

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import re
import sys
from collections import Counter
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
sys.path.insert(0, str(LLM_DIR))
sys.path.insert(0, str(EVAL_DIR))
import llm_extract as E1  # noqa: E402  (실험 대상: 원본 그대로 사용)
import llm_extract_v2 as E2  # noqa: E402
import llm_extract_v3 as E3  # noqa: E402
import llm_cls_v2 as C2  # noqa: E402  (v2의 1단계 분류)
from eval_extract import ASSET_RE, NO_INFO_WORDS, OS_WORDS  # noqa: E402  (기존 스코어러의 규칙을 그대로 재사용)

load_dotenv(PROJECT_DIR / ".env")

MODEL = "claude-haiku-5-5"
DEFAULT_DATA = EVAL_DIR / "extract_eval.jsonl"
RESULTS_CSV = EVAL_DIR / "results" / "results_extract_metrics.csv"
RUNS_DIR = EVAL_DIR / "runs_extract_metrics"
HARD = "어려움"
FIELDS = ["asset_id", "os", "symptom"]
OUTCOMES = ["정답", "오답", "환각", "누락"]
ROWS = ["값 있음", "값 없음"]
EXTRACTORS = ["v1", "v2", "v3"]
NO_SYMPTOM_GOLD = "없음 (문의에 증상 정보가 없음)"
CSV_COLUMNS = ["date", "run_id", "name", "changes", "extractor", "model", "prompt_hash", "data_file", "n",
               "acc_asset_id", "acc_os", "acc_symptom", "f1_asset_id", "f1_os", "f1_symptom", "macro_f1",
               "full_match_acc", "hard_full_match_acc", "hallucination_count", "error_count", "run_dir"]
# 키/모델 문제는 재시도해도 소용없으므로 전체 실행을 멈춘다.
FATAL_ERRORS = (anthropic.AuthenticationError, anthropic.PermissionDeniedError, anthropic.NotFoundError)

JUDGE_SYSTEM = """당신은 정보 추출 결과를 채점하는 심판입니다. 예측 텍스트가 정답 증상과 같은 증상을 말하는지 판단합니다.

규칙
- 단어가 아니라 의미를 봅니다. 표현이 달라도 같은 문제 상황이면 일치입니다.
  예: "꺼지는"과 "꺼짐"은 같은 의미입니다. "안 되는"과 "안된다"는 같은 의미입니다.
- 일부만 겹치고 다른 문제를 말하면 불일치입니다.
- 예측 텍스트에 자산 번호나 운영체제 설명이 섞여 있을 수 있습니다. 증상(문제 상황) 부분만 보세요.
- 정답 증상이 "없음"이면, 예측 텍스트가 증상이 없다거나 정보가 없다고 말할 때만 일치입니다.
- 예측 텍스트에 증상이 없는데 정답 증상이 있으면 불일치입니다.

설명 없이 JSON 한 줄만 출력하세요: {"match": true} 또는 {"match": false}"""


# ---------- 입력 ----------

def parse_args():
    ap = argparse.ArgumentParser(description="정보 추출 평가 (필드별 분류 지표)")
    ap.add_argument("--extractor", choices=EXTRACTORS, default=None, help="v1: llm_extract.py, v2: llm_extract_v2.py")
    ap.add_argument("--rescore", default=None, metavar="RUN_ID",
                    help="저장된 실행의 추출 결과를 다시 채점한다. 추출기는 호출하지 않는다.")
    ap.add_argument("--no-judge", action="store_true", help="증상 심판 API 호출을 끄고 키워드 규칙으로 판단")
    ap.add_argument("--data", default=str(DEFAULT_DATA))
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--name", default=None)
    ap.add_argument("--changes", default=None)
    args = ap.parse_args()
    if args.workers < 1:
        ap.error("--workers는 1 이상이어야 합니다.")
    if args.extractor is None and args.rescore is None:
        ap.error("--extractor v1 또는 v2를 지정하거나 --rescore RUN_ID를 지정하세요.")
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
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as e:
                raise SystemExit(f"{path}:{lineno} JSON 파싱 실패: {e}")
            for key in ("id", "question", "asset_id", "os_aliases", "symptom_keywords"):
                if key not in row:
                    raise SystemExit(f"{path}:{lineno} 필드 '{key}'가 없습니다.")
            items.append(row)  # optional 'symptom', 'difficulty'는 없어도 동작한다
    if limit is not None:
        items = items[:limit]
    if not items:
        raise SystemExit(f"{path}에 평가할 항목이 없습니다.")
    return items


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


# ---------- 추출기 (원본 프롬프트 사용) ----------

def call(client, system, user_text, max_tokens):
    resp = client.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user_text}],
    )
    return "".join(b.text for b in resp.content if getattr(b, "type", None) == "text")


def extract_v1(client, inquiry):
    """llm_extract.py: 문의 원문만 넣는다."""
    return call(client, E1.SYSTEM_PROMPT, inquiry, 1024).strip(), None


def extract_v2(client, inquiry):
    """llm_extract_v2.py: 1단계 분류 결과를 사전 분류로 넣는다."""
    _, label = C2.classify_inquiry(client, inquiry)
    user_text = f"[사전 분류] {label or '미분류'}\n[문의] {inquiry}"
    return call(client, E2.EXTRACT_SYSTEM_PROMPT, user_text, 2048), label


def extract_v3(client, inquiry):
    """llm_extract_v3.py: v2와 같은 파이프라인, 운영체제 판단 규칙과 예시만 개선."""
    _, label = C2.classify_inquiry(client, inquiry)
    user_text = f"[사전 분류] {label or '미분류'}\n[문의] {inquiry}"
    return call(client, E3.EXTRACT_SYSTEM_PROMPT, user_text, 2048), label


EXTRACTOR_FNS = {"v1": extract_v1, "v2": extract_v2, "v3": extract_v3}


def prompt_text_of(extractor):
    if extractor == "v1":
        return E1.SYSTEM_PROMPT
    if extractor == "v2":
        return E2.EXTRACT_SYSTEM_PROMPT
    return E3.EXTRACT_SYSTEM_PROMPT


def prompt_hash_of(extractor):
    return hashlib.sha256(prompt_text_of(extractor).encode("utf-8")).hexdigest()[:12]


# ---------- 채점: 공통 ----------

def norm(s):
    return re.sub(r"\s+", "", s).lower()


def judged_text(extractor, output):
    """v2는 <reasoning> 블록을 뺀 나머지로 판단한다 (추론에는 후보 값이 들어 있어 채점을 흐린다)."""
    if extractor in ("v2", "v3"):
        return re.sub(r"<reasoning>.*?</reasoning>", "", output, flags=re.S).strip()
    return output.strip()


def gold_symptom_text(item):
    """정답 증상 문구. 선택 필드 symptom이 있으면 쓰고, 없으면 symptom_keywords를 " / "로 잇는다."""
    return item.get("symptom") or " / ".join(item.get("symptom_keywords") or [])


def is_none(text):
    """'정보 없음'을 말하는지. 빈 텍스트도 값이 없는 것으로 본다."""
    return not text.strip() or any(w in text for w in NO_INFO_WORDS)


def asset_outcome(item, text):
    tokens = ASSET_RE.findall(text)
    if item["asset_id"]:
        if norm(item["asset_id"]) in norm(text):
            return "정답"
        return "오답" if tokens else "누락"
    return "환각" if tokens else "정답"


def os_outcome(item, text):
    n_text = norm(text)
    present = any(norm(w) in n_text for w in OS_WORDS)
    if item["os_aliases"]:
        if any(norm(a) in n_text for a in item["os_aliases"]):
            return "정답"
        return "오답" if present else "누락"
    return "환각" if present else "정답"


def judge_symptom(client, gold_text, pred_text):
    """Haiku 심판: 의미가 같은지 판단. 반환: (match, 원문 응답). 형식이 깨지면 ValueError."""
    user = f"정답 증상: {gold_text}\n예측 텍스트: {pred_text}\n\nJSON 한 줄로만 답하세요."
    # max_tokens를 작게 두면 thinking 블록만 나오고 텍스트가 비어 판정이 실패한다 (실제로 확인함)
    resp = client.messages.create(model=MODEL, max_tokens=1024, system=JUDGE_SYSTEM,
                                  messages=[{"role": "user", "content": user}])
    reply = "".join(b.text for b in resp.content if getattr(b, "type", None) == "text").strip()
    m = re.search(r"\{.*?\}", reply, re.S)
    obj = json.loads(m.group(0)) if m else {}
    if not isinstance(obj.get("match"), bool):
        raise ValueError(f"심판 응답 형식 오류: {reply[:200]}")
    return obj["match"], reply


def symptom_outcome(item, text, client):
    """client가 None이면 키워드 규칙, 있으면 심판 호출. 반환: (outcome, 심판 원문 또는 None)."""
    gold = gold_symptom_text(item)
    if not text.strip():  # 예측 텍스트가 비어 있으면 심판을 부르지 않는다
        return ("누락" if gold else "정답"), None
    if client is not None:
        match, raw = judge_symptom(client, gold if gold else NO_SYMPTOM_GOLD, text)
        if gold:
            if match:
                return "정답", raw
            return ("누락" if is_none(text) else "오답"), raw
        return ("정답" if match else "환각"), raw
    # 키워드 규칙 (--no-judge): 의미 비교가 아니라 문자열 포함 여부
    if gold:
        kws = [k for k in (item.get("symptom_keywords") or []) if k] or [gold]
        if any(norm(k) in norm(text) for k in kws):
            return "정답", None
        return ("누락" if is_none(text) else "오답"), None
    return ("정답" if is_none(text) else "환각"), None


def score_fields(item, text, client):
    """필드별 outcome과 심판 원문을 돌려준다. client가 None이면 심판을 쓰지 않는다."""
    sym, raw = symptom_outcome(item, text, client)
    outcome = {"asset_id": asset_outcome(item, text), "os": os_outcome(item, text), "symptom": sym}
    return outcome, ({"symptom": raw} if raw is not None else {})


def base_record(item):
    return {"id": item["id"], "question": item["question"], "difficulty": item.get("difficulty"),
            "gold": {"asset_id": item["asset_id"], "os_aliases": item["os_aliases"],
                     "symptom": gold_symptom_text(item)},
            "label": None, "output": None, "predicted": None, "judge": None, "outcome": None, "error": None}


def predict_item(client, item, extractor):
    """추출만 수행한다. 오류는 기록하고 재시도하지 않는다 (치명 오류는 전체 중단)."""
    rec = base_record(item)
    try:
        output, label = EXTRACTOR_FNS[extractor](client, item["question"])
    except FATAL_ERRORS:
        raise
    except Exception as e:
        rec["error"] = describe_error(e)
        return rec
    rec["output"], rec["label"] = output, label
    return rec


def finalize(judge_client, item, extractor, rec):
    """저장된 출력(또는 오류)에 채점을 적용한다. 오류 문항은 전 필드 누락으로 본다."""
    if rec["error"] is not None or rec["output"] is None:
        rec["outcome"] = {f: "누락" for f in FIELDS}
        return rec
    text = judged_text(extractor, rec["output"])
    rec["predicted"] = {"asset_tokens": ASSET_RE.findall(text),
                        "os_words": [w for w in OS_WORDS if norm(w) in norm(text)],
                        "text": text}
    try:
        rec["outcome"], rec["judge"] = score_fields(item, text, judge_client)
    except FATAL_ERRORS:
        raise
    except Exception as e:
        rec["error"] = describe_error(e)
        rec["outcome"] = {f: "누락" for f in FIELDS}
        rec["judge"] = None
    return rec


def run_parallel(job, inputs, workers):
    results = [None] * len(inputs)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {ex.submit(job, x): i for i, x in enumerate(inputs)}
        done = 0
        try:
            for fut in as_completed(futures):
                results[futures[fut]] = fut.result()
                done += 1
                if done % 10 == 0 or done == len(inputs):
                    print(f"  진행: {done}/{len(inputs)}", file=sys.stderr)
        except FATAL_ERRORS as e:
            for f in futures:
                f.cancel()
            raise SystemExit(f"[중단] 인증/모델 오류라 실행을 멈춥니다: {describe_error(e)}")
    return results


# ---------- 지표 ----------

def field_metrics(records, field):
    """정보 추출용 F1 (정답 값 기준).
    - 대상: 값이 있어야 하는 문항(gold 있음)과, 값을 뽑아낸 문항(예측 값 있음, 즉 정답/오답/환각).
    - TP = 값이 있어야 하는 문항에서 정답 값을 낸 경우
    - FP = 예측 값은 냈지만 틀린 경우(오답) + 정답이 없는데 값을 만든 경우(환각)
    - FN = 값이 있어야 하는데 정답을 내지 못한 경우(누락 + 오답)
    - 정답 없음인데 "없음"이라고 한 경우(정답 행)는 F1 계산에서 제외한다. 이 항목이 F1을 부풀리던 원인이다.
    - accuracy는 전체 문항에서 정답 행까지 포함해 계산한다 (세 필드 평균 accuracy에 쓰인다).
    """
    counts = Counter(r["outcome"][field] for r in records)
    n = len(records)
    tp = sum(1 for r in records if gold_has(r["gold"], field) and r["outcome"][field] == "정답")
    fp = sum(1 for r in records if r["outcome"][field] in ("오답", "환각"))
    fn = sum(1 for r in records if gold_has(r["gold"], field) and r["outcome"][field] in ("오답", "누락"))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"counts": {o: counts[o] for o in OUTCOMES}, "accuracy": counts["정답"] / n,
            "precision": precision, "recall": recall, "f1": f1}


def compute_metrics(records):
    n = len(records)
    fields = {f: field_metrics(records, f) for f in FIELDS}
    full = [all(r["outcome"][f] == "정답" for f in FIELDS) for r in records]
    hard = [ok for r, ok in zip(records, full) if r.get("difficulty") == HARD]
    return {
        "n": n,
        "fields": fields,
        "accuracy": sum(fields[f]["accuracy"] for f in FIELDS) / 3,
        "macro_f1": sum(fields[f]["f1"] for f in FIELDS) / 3,
        "full_match_acc": sum(full) / n,
        "hard_n": len(hard),
        "hard_full_match_acc": (sum(hard) / len(hard)) if hard else None,
        # 환각이 한 필드라도 있는 문항 수
        "hallucination_count": sum(1 for r in records if any(r["outcome"][f] == "환각" for f in FIELDS)),
        "hallucination_by_field": {f: fields[f]["counts"]["환각"] for f in FIELDS},
        "error_count": sum(1 for r in records if r["error"]),
    }


def gold_has(gold, field):
    if field == "asset_id":
        return bool(gold["asset_id"])
    if field == "os":
        return bool(gold["os_aliases"])
    return bool(gold["symptom"])


def confusion_matrix(records, field):
    """행 = gold 상태, 열 = 결과. 행 합과 전체 합을 검사한다."""
    m = {row: {o: 0 for o in OUTCOMES} for row in ROWS}
    for r in records:
        row = "값 있음" if gold_has(r["gold"], field) else "값 없음"
        m[row][r["outcome"][field]] += 1
    n = len(records)
    gold_pos = sum(1 for r in records if gold_has(r["gold"], field))
    gold_neg_err = sum(1 for r in records if not gold_has(r["gold"], field) and r["error"])
    assert sum(m["값 있음"].values()) == gold_pos, f"{field}: 값 있음 행 합 불일치"
    assert sum(m["값 없음"].values()) == n - gold_pos, f"{field}: 값 없음 행 합 불일치"
    assert sum(sum(row.values()) for row in m.values()) == n, f"{field}: 전체 합이 n과 다름"
    assert m["값 있음"]["환각"] == 0, f"{field}: 값 있음 행에 환각이 있음"
    assert m["값 없음"]["오답"] == 0, f"{field}: 값 없음 행에 오답이 있음"
    # 값 없음 행의 누락은 API 오류 문항뿐이어야 한다
    assert m["값 없음"]["누락"] == gold_neg_err, f"{field}: 값 없음 행의 누락이 오류 문항과 다름"
    return m


# ---------- 파일 ----------

def check_results_header():
    """헤더가 다르면 실행 전에 중단한다. API를 쓰기 전에 확인해야 낭비가 없다."""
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
        w.writerow(["gold 상태"] + OUTCOMES + ["합계"])
        for row in ROWS:
            vals = [matrix[row][o] for o in OUTCOMES]
            w.writerow([row] + vals + [sum(vals)])


def save_confusion_png(path, field, matrix, n):
    data = [[matrix[row][o] for o in OUTCOMES] for row in ROWS]
    vmax = max(max(r) for r in data) or 1
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    im = ax.imshow(data, cmap="Blues", vmin=0, vmax=vmax)
    ax.set_xticks(range(4))
    ax.set_xticklabels(["Correct", "Wrong", "Hallucination", "Missing"])
    ax.set_yticks(range(2))
    ax.set_yticklabels(["Gold has value", "Gold empty"])
    for i in range(2):
        for j in range(4):
            ax.text(j, i, str(data[i][j]), ha="center", va="center", fontsize=14,
                    color="white" if data[i][j] > vmax / 2 else "black")
    ax.set_title(f"{field} confusion (n={n})")
    ax.set_xlabel("Outcome")
    ax.set_ylabel("Gold status")
    fig.colorbar(im, ax=ax, fraction=0.046)
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def matrix_text(field, matrix):
    head = f"[{field}]  gold 상태      " + "".join(f"{o:>6}" for o in OUTCOMES) + "    합계"
    lines = [head]
    for row in ROWS:
        vals = [matrix[row][o] for o in OUTCOMES]
        lines.append(f"       {row:<10}" + "".join(f"{v:>6}" for v in vals) + f"{sum(vals):>8}")
    return "\n".join(lines)


def make_row(run_meta, m, run_dir_name):
    f = m["fields"]
    return {"date": run_meta["date"], "run_id": run_meta["run_id"], "name": run_meta["name"],
            "changes": run_meta["changes"], "extractor": run_meta["extractor"], "model": MODEL,
            "prompt_hash": run_meta["prompt_hash"], "data_file": run_meta["data_file"], "n": m["n"],
            "acc_asset_id": fmt(f["asset_id"]["accuracy"]), "acc_os": fmt(f["os"]["accuracy"]),
            "acc_symptom": fmt(f["symptom"]["accuracy"]),
            "f1_asset_id": fmt(f["asset_id"]["f1"]), "f1_os": fmt(f["os"]["f1"]),
            "f1_symptom": fmt(f["symptom"]["f1"]), "macro_f1": fmt(m["macro_f1"]),
            "full_match_acc": fmt(m["full_match_acc"]), "hard_full_match_acc": fmt(m["hard_full_match_acc"]),
            "hallucination_count": m["hallucination_count"], "error_count": m["error_count"],
            "run_dir": run_dir_name}


def finish_run(run_meta, records):
    """지표와 혼동행렬을 계산하고 실행 폴더와 CSV를 저장한다."""
    n = len(records)
    m = compute_metrics(records)
    matrices = {f: confusion_matrix(records, f) for f in FIELDS}  # 여기서 assert 실패하면 저장하지 않는다

    run_dir = RUNS_DIR / run_meta["run_id"]
    run_dir.mkdir(parents=True, exist_ok=False)
    (run_dir / "run.json").write_text(json.dumps(run_meta, ensure_ascii=False, indent=2), encoding="utf-8")
    with open(run_dir / "predictions.jsonl", "w", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    (run_dir / "metrics.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    for f in FIELDS:
        write_confusion_csv(run_dir / f"confusion_{f}.csv", matrices[f])
        save_confusion_png(run_dir / f"confusion_{f}.png", f, matrices[f], n)

    append_results_row(make_row(run_meta, m, f"runs_extract_metrics/{run_meta['run_id']}"))

    print()
    print(f"run_id={run_meta['run_id']}  extractor={run_meta['extractor']}  model={MODEL}  n={n}")
    for f in FIELDS:
        fm = m["fields"][f]
        print(f"  {f:<9} acc={fm['accuracy']:.4f}  F1={fm['f1']:.4f}  P={fm['precision']:.4f}  "
              f"R={fm['recall']:.4f}  counts={fm['counts']}")
    print(f"  accuracy(평균)={m['accuracy']:.4f}  macro_F1={m['macro_f1']:.4f}")
    hard = "-" if m["hard_full_match_acc"] is None else format(m["hard_full_match_acc"], ".4f")
    print(f"  full_match={m['full_match_acc']:.4f}  hard_full_match={hard} (n={m['hard_n']})")
    print(f"  hallucination_count={m['hallucination_count']}  error_count={m['error_count']}")
    print()
    for f in FIELDS:
        print(matrix_text(f, matrices[f]))
        print()
    print(f"run dir: {run_dir}")
    print(f"csv:     {RESULTS_CSV}")


# ---------- main ----------

def run_extraction(args):
    name, changes = resolve_name_changes(args)
    check_results_header()
    client = make_client()
    items = load_dataset(Path(args.data), args.limit)
    now = dt.datetime.now()
    run_id = f"{now:%Y%m%d-%H%M%S}_{sanitize(name)}"
    judge_client = None if args.no_judge else client
    print(f"run_id={run_id}  extractor={args.extractor}  model={MODEL}  n={len(items)}  "
          f"judge={'off' if args.no_judge else 'on'}")

    def job(item):
        return finalize(judge_client, item, args.extractor, predict_item(client, item, args.extractor))

    records = run_parallel(job, items, args.workers)
    run_meta = {"run_id": run_id, "date": now.strftime("%Y-%m-%d %H:%M:%S"), "name": name,
                "changes": changes, "extractor": args.extractor, "model": MODEL,
                "prompt_hash": prompt_hash_of(args.extractor),
                "classifier_prompt_hash": (hashlib.sha256(C2.SYSTEM_PROMPT.encode("utf-8")).hexdigest()[:12]
                                           if args.extractor == "v2" else None),
                "data_file": str(Path(args.data).resolve()), "limit": args.limit,
                "judge_used": judge_client is not None, "judge_model": MODEL, "rescored_from": None}
    finish_run(run_meta, records)


def run_rescore(args):
    """저장된 출력(output, label, error)을 현재 채점 규칙으로 다시 채점한다. 추출기는 호출하지 않는다."""
    old_dir = RUNS_DIR / args.rescore
    old = json.loads((old_dir / "run.json").read_text(encoding="utf-8"))
    saved = [json.loads(line) for line in
             (old_dir / "predictions.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    name = args.name or f"{old['name']}_rescore"
    changes = args.changes or "채점 규칙 변경 후 재채점 (추출기 재호출 없음)"
    check_results_header()
    judge_client = None if args.no_judge else make_client()
    items = {it["id"]: it for it in load_dataset(Path(old["data_file"]), None)}
    missing = [r["id"] for r in saved if r["id"] not in items]
    if missing:
        raise SystemExit(f"데이터 파일에 없는 문항이 있습니다: {missing[:5]}")

    def job(r):
        rec = base_record(items[r["id"]])
        rec.update({"label": r.get("label"), "output": r.get("output"), "error": r.get("error")})
        return finalize(judge_client, items[r["id"]], old["extractor"], rec)

    records = run_parallel(job, saved, args.workers)
    now = dt.datetime.now()
    run_id = f"{now:%Y%m%d-%H%M%S}_rescore_{sanitize(name)}"
    run_meta = {"run_id": run_id, "date": now.strftime("%Y-%m-%d %H:%M:%S"), "name": name,
                "changes": changes, "extractor": old["extractor"], "model": MODEL,
                "prompt_hash": old["prompt_hash"], "classifier_prompt_hash": old.get("classifier_prompt_hash"),
                "data_file": old["data_file"], "limit": None,
                "judge_used": judge_client is not None, "judge_model": MODEL,
                "rescored_from": args.rescore}
    print(f"재채점: {args.rescore} -> {run_id}")
    finish_run(run_meta, records)


def main():
    args = parse_args()
    if args.rescore:
        run_rescore(args)
    else:
        run_extraction(args)


if __name__ == "__main__":
    main()
