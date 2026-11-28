#!/usr/bin/env python3
"""정보 추출(자산 ID, OS, 증상) 평가 스크립트.

사용 예:
  /home/sangho/fde/venv/bin/python it_web/eval/eval_extract.py --extractor v1 --name extract_v1_baseline --changes "..."
  /home/sangho/fde/venv/bin/python it_web/eval/eval_extract.py --extractor v2 --name extract_v2 --changes "..."

추출기
  v1: llm_extract.py 원본 프롬프트. 문의 원문만 입력하고 자연어 한두 문장을 받는다.
  v2: llm_extract_v2.py 원본 프롬프트. 1단계 분류(llm_cls_v2.classify_inquiry)를 거친 사전 분류를 함께 넣고,
      <asset_id>, <os>, <symptom>, <summary> 태그를 받는다. 파이프라인과 같은 순서로 실행한다.

채점 규칙 (문자열 기반, 두 추출기에 같은 규칙을 적용)
  - 판단 대상 텍스트: v1은 응답 전체, v2는 <reasoning> 블록을 뺀 나머지 (태그와 summary 포함).
  - asset_id: 정답이 있으면 응답에 정답 ID가 (공백과 대소문자 무시하고) 들어 있어야 맞음.
              정답이 없으면 응답에 자산 ID 형태의 토큰이 하나도 없어야 맞음.
  - os: os_aliases 중 하나라도 응답에 있으면 맞음. 정답이 없으면 OS 키워드가 하나도 없어야 맞음.
  - symptom: symptom_keywords 중 하나라도 응답에 있으면 맞음. 정답이 없으면 "없음"이 있어야 맞음.
  - 환각(hallucination): 응답에 나온 자산 ID 토큰 중 문의 원문에 없는 것. 1건 이상이면 환각 문항으로 집계.
  - full_match: 세 필드가 모두 맞은 문항 비율.
  - 주의: 문자열 포함 검사는 의미를 완전히 보지 못한다. 그래서 예측 샘플을 함께 확인해야 한다.

산출물
  runs_extract/<run_id>/run.json, predictions.jsonl, metrics.json
  results/results_extract.csv  (분류 결과 CSV와 분리된 누적 로그, append-only)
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
from dotenv import load_dotenv

EVAL_DIR = Path(__file__).resolve().parent
IT_WEB_DIR = EVAL_DIR.parent
PROJECT_DIR = IT_WEB_DIR.parent
LLM_DIR = PROJECT_DIR / "experiments" / "week1" / "llm"
sys.path.insert(0, str(LLM_DIR))
import llm_extract as E1  # noqa: E402  (실험 대상: 원본 그대로 사용)
import llm_extract_v2 as E2  # noqa: E402
import llm_cls_v2 as C2  # noqa: E402  (v2 파이프라인의 1단계 분류)

load_dotenv(PROJECT_DIR / ".env")

MODEL = "claude-haiku-5-5"
DEFAULT_DATA = EVAL_DIR / "extract_eval.jsonl"
RESULTS_CSV = EVAL_DIR / "results" / "results_extract.csv"
RUNS_DIR = EVAL_DIR / "runs_extract"
HARD = "어려움"
FIELDS = ["asset_id", "os", "symptom"]
EXTRACTORS = ["v1", "v2"]
# PC-1023, DEV-M2 같은 자산 ID 형태. 한글 조사가 바로 붙은 경우(NB-310은)도 잡도록 \b 대신 lookaround를 쓴다.
ASSET_RE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]{2,}-[A-Za-z0-9]+(?![A-Za-z0-9])")
NO_INFO_WORDS = ("없음", "없다", "없습니다", "없는", "없고")  # "증상은 없다고" 같은 표현도 정보 없음으로 본다
OS_WORDS = ["윈도우", "windows", "macos", "맥", "리눅스", "linux", "ubuntu", "우분투",
            "android", "안드로이드", "ios"]
CSV_COLUMNS = (["date", "run_id", "name", "changes", "extractor", "model", "prompt_hash", "data_file",
                "n", "asset_id_acc", "os_acc", "symptom_acc", "full_match_acc", "hard_full_match_acc",
                "hallucination_rate", "error_count", "run_dir"])
MAX_TOKENS = 2048


# ---------- 입력 ----------

def parse_args():
    ap = argparse.ArgumentParser(description="정보 추출 평가")
    ap.add_argument("--extractor", choices=EXTRACTORS, default=None, help="v1: llm_extract.py, v2: llm_extract_v2.py")
    ap.add_argument("--rescore", default=None,
                    help="저장된 실행 폴더 이름(run_id)을 현재 채점 규칙으로 다시 채점한다. API를 호출하지 않는다.")
    ap.add_argument("--data", default=str(DEFAULT_DATA))
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--name", default=None)
    ap.add_argument("--changes", default=None)
    args = ap.parse_args()
    if args.workers < 1:
        ap.error("--workers는 1 이상이어야 합니다.")
    return args


def resolve_name_changes(args):
    interactive = sys.stdin.isatty()
    name, changes = args.name, args.changes
    if name is None and interactive:
        name = input("실험 이름: ").strip()
    if changes is None and interactive:
        changes = input("직전 실행 이후 바뀐 점: ").strip()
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
            items.append(row)
    if limit is not None:
        items = items[:limit]
    if not items:
        raise SystemExit(f"{path}에 평가할 항목이 없습니다.")
    return items


# ---------- 추출기 ----------

def call(client, system, user_text, max_tokens=MAX_TOKENS):
    resp = client.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user_text}],
    )
    return "".join(b.text for b in resp.content if getattr(b, "type", None) == "text")


def run_v1(client, inquiry):
    """llm_extract.py: 문의 원문만 넣는다. 파이프라인 원본과 동일."""
    return call(client, E1.SYSTEM_PROMPT, inquiry, max_tokens=1024), None


def run_v2(client, inquiry):
    """llm_extract_v2.py: 1단계 분류 결과를 사전 분류로 넣는다. 파이프라인과 동일."""
    _, label = C2.classify_inquiry(client, inquiry)
    user_text = f"[사전 분류] {label or '미분류'}\n[문의] {inquiry}"
    return call(client, E2.EXTRACT_SYSTEM_PROMPT, user_text), label


EXTRACTOR_FNS = {"v1": run_v1, "v2": run_v2}


# ---------- 채점 ----------

def norm(s):
    return re.sub(r"\s+", "", s).lower()


def judged_text(extractor, output):
    """v2는 <reasoning> 블록(추론 과정)을 빼고 판단한다. 추론에는 후보 값이 들어가 채점을 흐리기 때문이다."""
    if extractor == "v2":
        return re.sub(r"<reasoning>.*?</reasoning>", "", output, flags=re.S)
    return output


def score_item(item, text):
    """문항 하나를 채점한다. 반환: 필드별 정오, 환각 토큰 목록."""
    q_tokens = {t.upper() for t in ASSET_RE.findall(item["question"])}
    p_tokens = {t.upper() for t in ASSET_RE.findall(text)}
    hallucinated = sorted(p_tokens - q_tokens)
    n_text = norm(text)

    if item["asset_id"]:
        ok_asset = norm(item["asset_id"]) in n_text
    else:
        ok_asset = len(p_tokens) == 0

    if item["os_aliases"]:
        ok_os = any(norm(a) in n_text for a in item["os_aliases"])
    else:
        ok_os = not any(norm(w) in n_text for w in OS_WORDS)

    if item["symptom_keywords"]:
        ok_sym = any(norm(k) in n_text for k in item["symptom_keywords"])
    else:
        ok_sym = any(w in text for w in NO_INFO_WORDS)

    return {"asset_id": ok_asset, "os": ok_os, "symptom": ok_sym}, hallucinated


def predict_item(client, item, extractor):
    rec = {"id": item["id"], "question": item["question"], "difficulty": item.get("difficulty"),
           "gold": {"asset_id": item["asset_id"], "os_aliases": item["os_aliases"],
                    "symptom_keywords": item["symptom_keywords"]},
           "label": None, "output": None, "field_ok": None, "hallucinated": [], "error": None}
    try:
        output, label = EXTRACTOR_FNS[extractor](client, item["question"])
    except Exception as e:  # 재시도 없이 오류로 기록
        msg = str(e).replace(os.getenv("CLAUDE_API_KEY") or "__none__", "***")
        rec["error"] = f"{type(e).__name__}: {msg}"
        rec["field_ok"] = {f: False for f in FIELDS}
        return rec
    rec["label"] = label
    rec["output"] = output
    field_ok, hallucinated = score_item(item, judged_text(extractor, output))
    rec["field_ok"] = field_ok
    rec["hallucinated"] = hallucinated
    return rec


def run_all(client, items, extractor, workers):
    results = [None] * len(items)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {ex.submit(predict_item, client, item, extractor): i for i, item in enumerate(items)}
        done = 0
        for fut in as_completed(futures):
            results[futures[fut]] = fut.result()
            done += 1
            if done % 10 == 0 or done == len(items):
                print(f"  진행: {done}/{len(items)}", file=sys.stderr)
    return results


def compute_metrics(records):
    n = len(records)
    per_field = {f: sum(1 for r in records if r["field_ok"][f]) / n for f in FIELDS}
    full = [all(r["field_ok"].values()) for r in records]
    hard = [ok for r, ok in zip(records, full) if r.get("difficulty") == HARD]
    halluc = sum(1 for r in records if r["hallucinated"])
    return {
        "n": n,
        "asset_id_acc": per_field["asset_id"],
        "os_acc": per_field["os"],
        "symptom_acc": per_field["symptom"],
        "full_match_acc": sum(full) / n,
        "hard_n": len(hard),
        "hard_full_match_acc": (sum(hard) / len(hard)) if hard else None,
        "hallucination_count": halluc,
        "hallucination_rate": halluc / n,
        "error_count": sum(1 for r in records if r["error"]),
    }


# ---------- 파일 ----------

def check_results_header():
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


def make_row(run_meta, m, prompt_hash, run_dir_name):
    return {"date": run_meta["date"], "run_id": run_meta["run_id"], "name": run_meta["name"],
            "changes": run_meta["changes"], "extractor": run_meta["extractor"], "model": MODEL,
            "prompt_hash": prompt_hash, "data_file": run_meta["data_file"], "n": m["n"],
            "asset_id_acc": fmt(m["asset_id_acc"]), "os_acc": fmt(m["os_acc"]),
            "symptom_acc": fmt(m["symptom_acc"]), "full_match_acc": fmt(m["full_match_acc"]),
            "hard_full_match_acc": fmt(m["hard_full_match_acc"]),
            "hallucination_rate": fmt(m["hallucination_rate"]), "error_count": m["error_count"],
            "run_dir": run_dir_name}


def rescore_run(run_id, name_suffix, changes):
    """저장된 추출 결과를 현재 채점 규칙으로 다시 채점한다. 원본 predictions/metrics는 건드리지 않고
    *_rescored 파일을 따로 쓴 뒤, 결과 CSV에 재채점 행을 추가한다."""
    run_dir = RUNS_DIR / run_id
    meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    items = {it["id"]: it for it in load_dataset(Path(meta["data_file"]), None)}
    records = [json.loads(line) for line in open(run_dir / "predictions.jsonl", encoding="utf-8")]
    for r in records:
        if r["error"] or r["output"] is None:
            continue
        field_ok, hallucinated = score_item(items[r["id"]], judged_text(meta["extractor"], r["output"]))
        r["field_ok"], r["hallucinated"] = field_ok, hallucinated
    m = compute_metrics(records)
    prompt_text = E1.SYSTEM_PROMPT if meta["extractor"] == "v1" else E2.EXTRACT_SYSTEM_PROMPT
    prompt_hash = hashlib.sha256(prompt_text.encode("utf-8")).hexdigest()[:12]

    with open(run_dir / "predictions_rescored.jsonl", "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (run_dir / "metrics_rescored.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")

    now = dt.datetime.now()
    row_meta = {"run_id": f"{now:%Y%m%d-%H%M%S}_rescore_{run_id}", "date": now.strftime("%Y-%m-%d %H:%M:%S"),
                "name": f"{meta['name']}{name_suffix}", "changes": changes, "extractor": meta["extractor"],
                "data_file": meta["data_file"]}
    check_results_header()
    append_results_row(make_row(row_meta, m, prompt_hash, f"runs_extract/{run_id}"))
    print(f"재채점: {run_id}")
    print(f"n={m['n']}  asset_id={m['asset_id_acc']:.4f}  os={m['os_acc']:.4f}  symptom={m['symptom_acc']:.4f}")
    print(f"full_match={m['full_match_acc']:.4f}  hard_full_match="
          f"{'-' if m['hard_full_match_acc'] is None else format(m['hard_full_match_acc'], '.4f')} (n={m['hard_n']})")
    print(f"hallucination={m['hallucination_count']} ({m['hallucination_rate']:.4f})")


# ---------- main ----------

def main():
    args = parse_args()
    if args.rescore:
        rescore_run(args.rescore, args.name or "_rescored", args.changes or "채점 규칙 수정 후 재채점 (API 재호출 없음)")
        return
    if args.extractor is None:
        raise SystemExit("--extractor v1 또는 v2를 지정하세요. 재채점만 할 때는 --rescore를 씁니다.")
    name, changes = resolve_name_changes(args)
    check_results_header()

    api_key = os.getenv("CLAUDE_API_KEY")
    if not api_key:
        raise SystemExit("CLAUDE_API_KEY가 .env에 설정되어 있지 않습니다.")
    client = anthropic.Anthropic(api_key=api_key, max_retries=0)

    items = load_dataset(Path(args.data), args.limit)
    prompt_text = E1.SYSTEM_PROMPT if args.extractor == "v1" else E2.EXTRACT_SYSTEM_PROMPT
    prompt_hash = hashlib.sha256(prompt_text.encode("utf-8")).hexdigest()[:12]
    now = dt.datetime.now()
    run_id = f"{now:%Y%m%d-%H%M%S}_{sanitize(name)}"
    run_dir = RUNS_DIR / run_id
    print(f"run_id={run_id}  extractor={args.extractor}  model={MODEL}  n={len(items)}")

    records = run_all(client, items, args.extractor, args.workers)
    m = compute_metrics(records)

    run_dir.mkdir(parents=True, exist_ok=False)
    data_path = str(Path(args.data).resolve())
    run_meta = {"run_id": run_id, "date": now.strftime("%Y-%m-%d %H:%M:%S"), "name": name,
                "changes": changes, "extractor": args.extractor, "model": MODEL,
                "prompt_hash": prompt_hash, "data_file": data_path, "limit": args.limit}
    (run_dir / "run.json").write_text(json.dumps(run_meta, ensure_ascii=False, indent=2), encoding="utf-8")
    with open(run_dir / "predictions.jsonl", "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (run_dir / "metrics.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")

    row = {"date": run_meta["date"], "run_id": run_id, "name": name, "changes": changes,
           "extractor": args.extractor, "model": MODEL, "prompt_hash": prompt_hash, "data_file": data_path,
           "n": m["n"], "asset_id_acc": fmt(m["asset_id_acc"]), "os_acc": fmt(m["os_acc"]),
           "symptom_acc": fmt(m["symptom_acc"]), "full_match_acc": fmt(m["full_match_acc"]),
           "hard_full_match_acc": fmt(m["hard_full_match_acc"]),
           "hallucination_rate": fmt(m["hallucination_rate"]), "error_count": m["error_count"],
           "run_dir": f"runs_extract/{run_id}"}
    append_results_row(row)

    print()
    print(f"n={m['n']}  asset_id={m['asset_id_acc']:.4f}  os={m['os_acc']:.4f}  symptom={m['symptom_acc']:.4f}")
    print(f"full_match={m['full_match_acc']:.4f}  hard_full_match="
          f"{'-' if m['hard_full_match_acc'] is None else format(m['hard_full_match_acc'], '.4f')} (n={m['hard_n']})")
    print(f"hallucination={m['hallucination_count']} ({m['hallucination_rate']:.4f})  error={m['error_count']}")
    print(f"run dir: {run_dir}")
    print(f"csv:     {RESULTS_CSV}")


if __name__ == "__main__":
    main()
