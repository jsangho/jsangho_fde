"""Few-NERD 추출 + 세부 분류 실행과 채점.

사용:
  venv/bin/python experiments/week1/llm_assignment/fewner/run_fewner.py --split dev --name v1_base --limit 20

- 입력: data/dev.jsonl 또는 data/test.jsonl (prepare_data.py가 만든 샘플)
- 출력: results/fewner/<name>.jsonl (문항별), results/fewner/<name>_summary.json (집계)
- 채점: (start, end, type)이 모두 정답과 같을 때만 맞은 것으로 본다 (exact micro-F1).
  보조 지표: 경계만 맞힌 F1(start, end), 경계가 맞은 것 중 유형 정확도.
"""

import argparse
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # common 패키지 import용
sys.path.insert(0, str(HERE))  # prepare_data import용

import anthropic  # noqa: E402

from common.llm import MODEL, ask  # noqa: E402
from prepare_data import RAW, label_names, load_split  # noqa: E402
from retrieve_fewshot import Retriever, type_glossary  # noqa: E402

RESULTS = HERE.parent / "results" / "fewner"

SYSTEM_V1 = """너는 개체명 인식기다. 입력은 토큰 목록이다. 문장에서 개체(named entity)를 모두 찾아, 각 개체의 시작 토큰 인덱스, 끝 토큰 인덱스(끝은 포함하지 않음), 세부 유형을 출력한다.

규칙:
- 인덱스는 입력에 표시된 [번호]를 그대로 쓴다. end는 개체의 마지막 토큰 번호 + 1이다.
- 유형은 아래 목록의 이름을 정확히 그대로 쓴다. 목록에 없는 유형은 쓰지 않는다.
- 개체가 없으면 빈 목록을 낸다.
- 설명 없이 JSON만 출력한다.

출력 형식:
{"entities": [{"start": 0, "end": 2, "type": "유형"}]}

유형 목록 (대분류-세부):
{types}
"""


CONVENTIONS_V2 = """
라벨 관례 (정답 데이터의 관례를 따른다):
- 국적·출신을 나타내는 형용사가 단독으로 쓰이면(예: Greek, Brazilian, American) location-GPE로 본다.
- 언어 이름(예: English, French, Spanish)은 other-language로 본다.
- 그 단어가 더 큰 고유명사의 일부이면(예: American Airlines, British Army) 그 고유명사 전체를 한 개체로 보고 그 유형을 쓴다.
- 개체 경계는 고유명사 전체 단위로 잡는다. 이름 앞의 일반 수식어는 개체에 넣지 않는다.
"""

SYSTEM_V2 = SYSTEM_V1.replace("유형 목록 (대분류-세부):", CONVENTIONS_V2 + "\n유형 목록 (대분류-세부):")

PROMPTS = {"v1": SYSTEM_V1, "v2": SYSTEM_V2, "v3": SYSTEM_V2, "v4": SYSTEM_V2, "v5": SYSTEM_V2}  # v3 = v2 + 고정 few-shot, v4 = v2 + 문항별 검색 few-shot


def fewshot_block(path: Path) -> str:
    """train 셋에서 뽑은 예시 (build_fewshot.py가 만든 파일)를 프롬프트 문자열로 바꾼다."""
    examples = json.loads(path.read_text(encoding="utf-8"))
    parts = ["\n예시 (정답 형식 그대로 따른다):"]
    for ex in examples:
        text = format_tokens(ex["tokens"])
        out = {"entities": [{"start": e["start"], "end": e["end"], "type": e["type"]} for e in ex["entities"]]}
        parts.append(f"입력: 토큰 {len(ex['tokens'])}개:\n{text}\n출력: {json.dumps(out, ensure_ascii=False)}")
    return "\n\n".join(parts)


def build_system(version: str, types: list[str]) -> str:
    system = PROMPTS[version].replace("{types}", "\n".join(f"- {t}" for t in types))
    if version == "v3":
        system += "\n" + fewshot_block(HERE / "data" / "fewshot_v3.json")
    return system


def demo_block(examples: list[dict]) -> str:
    """검색된 train 예시를 프롬프트 문자열로 바꾼다 (v4)."""
    parts = ["\n예시 (train 정답 형식 그대로 따른다, 입력 문장의 개체 표기와 유형 관례를 참고한다):"]
    for ex in examples:
        text = format_tokens(ex["tokens"])
        out = {"entities": [{"start": e["start"], "end": e["end"], "type": e["type"]} for e in ex["entities"]]}
        parts.append(f"입력: 토큰 {len(ex['tokens'])}개:\n{text}\n출력: {json.dumps(out, ensure_ascii=False)}")
    return "\n\n".join(parts)


def format_tokens(tokens: list[str]) -> str:
    return " ".join(f"[{i}]{t}" for i, t in enumerate(tokens))


def parse_prediction(text: str, n_tokens: int, types: set[str]) -> tuple[list[tuple], int, bool]:
    """모델 응답을 (start, end, type) 목록으로 바꾼다.

    반환: (예측 목록, 스키마 위반 개수, JSON 파싱 실패 여부)
    """
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return [], 0, True
    try:
        obj = json.loads(m.group(0))
        raw = obj.get("entities", [])
        if not isinstance(raw, list):
            raise ValueError("entities not a list")
    except (json.JSONDecodeError, ValueError, AttributeError):
        return [], 0, True

    preds, invalid = [], 0
    for e in raw:
        try:
            s, t, ty = int(e["start"]), int(e["end"]), str(e["type"])
        except (KeyError, TypeError, ValueError):
            invalid += 1
            continue
        if not (0 <= s < t <= n_tokens) or ty not in types:
            invalid += 1
            continue
        preds.append((s, t, ty))
    return sorted(set(preds)), invalid, False


def gold_set(entities: list[dict]) -> set[tuple]:
    return {(e["start"], e["end"], e["type"]) for e in entities}


class Counter:
    def __init__(self):
        self.tp = self.fp = self.fn = 0

    def add(self, pred: set, gold: set):
        self.tp += len(pred & gold)
        self.fp += len(pred - gold)
        self.fn += len(gold - pred)

    def prf(self) -> dict:
        p = self.tp / (self.tp + self.fp) if self.tp + self.fp else 0.0
        r = self.tp / (self.tp + self.fn) if self.tp + self.fn else 0.0
        f = 2 * p * r / (p + r) if p + r else 0.0
        return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f, 4),
                "tp": self.tp, "fp": self.fp, "fn": self.fn}


def run_one(item: dict, system: str, types: set[str]) -> dict:
    user = f"토큰 {len(item['tokens'])}개:\n{format_tokens(item['tokens'])}"
    last_err = None
    for attempt in range(3):
        try:
            text, usage = ask(system, user, max_tokens=4096)
            if text.strip():
                break
            last_err = RuntimeError("empty response")  # 빈 응답은 재시도
            time.sleep(1)
        except (anthropic.APIConnectionError, anthropic.RateLimitError, anthropic.InternalServerError) as e:
            last_err = e  # 일시 오류만 재시도
            time.sleep(2 ** attempt)
    else:
        return {"id": item["id"], "error": repr(last_err), "pred": [], "gold": sorted(gold_set(item["entities"]))}

    pred, invalid, parse_fail = parse_prediction(text, len(item["tokens"]), types)
    return {
        "id": item["id"],
        "raw": text,
        "pred": pred,
        "gold": sorted(gold_set(item["entities"])),
        "invalid": invalid,
        "parse_fail": parse_fail,
        "usage": usage,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "test"], required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--prompt", choices=sorted(PROMPTS), default="v3")
    ap.add_argument("--k", type=int, default=8, help="v4: 문항당 검색 예시 수")
    args = ap.parse_args()

    types = label_names(RAW / "test.parquet")[1:]  # 0번은 O
    type_set = set(types)
    items = [json.loads(line) for line in (HERE / "data" / f"{args.split}.jsonl").read_text(encoding="utf-8").splitlines()]
    if args.limit:
        items = items[: args.limit]

    if args.prompt in ("v4", "v5"):
        base = build_system("v2", types)  # v2 규칙 + 유형 목록
        train = load_split("train")
        retriever = Retriever(train)
        gloss = ""
        if args.prompt == "v5":  # v5 = v4 + 유형별 train 대표 표면형 용어집
            g = type_glossary(train, n=6)
            gloss = "\n유형별 대표 개체 (train에서 자주 쓰인 표기, 같은 유형의 개체를 찾을 때 참고한다):\n" + "\n".join(
                f"- {ty}: {', '.join(v)}" for ty, v in g.items())
        systems = {it["id"]: base + gloss + "\n" + demo_block(retriever.demos(it["tokens"], args.k)) for it in items}
        run = lambda it: run_one(it, systems[it["id"]], type_set)  # noqa: E731
    else:
        system = build_system(args.prompt, types)
        run = lambda it: run_one(it, system, type_set)  # noqa: E731

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        rows = list(ex.map(run, items))

    exact, boundary = Counter(), Counter()
    type_ok = type_total = 0
    usage_in = usage_out = 0
    errors = parse_fails = invalids = 0
    for r in rows:
        if "error" in r:
            errors += 1
        parse_fails += int(r.get("parse_fail", False))
        invalids += r.get("invalid", 0)
        usage_in += r.get("usage", {}).get("input_tokens", 0)
        usage_out += r.get("usage", {}).get("output_tokens", 0)
        pred = set(map(tuple, r["pred"]))
        gold = set(map(tuple, r["gold"]))
        exact.add(pred, gold)
        boundary.add({(s, t) for s, t, _ in pred}, {(s, t) for s, t, _ in gold})
        # 경계가 맞은 개체 중 유형이 맞은 비율
        gb = {(s, t): ty for s, t, ty in gold}
        for s, t, ty in pred:
            if (s, t) in gb:
                type_total += 1
                type_ok += int(gb[(s, t)] == ty)

    summary = {
        "name": args.name,
        "prompt": args.prompt,
        "split": args.split,
        "model": MODEL,
        "n": len(rows),
        "exact_micro": exact.prf(),
        "boundary_only": boundary.prf(),
        "type_acc_on_boundary_match": round(type_ok / type_total, 4) if type_total else None,
        "errors": errors,
        "parse_fail": parse_fails,
        "schema_invalid_entities": invalids,
        "usage": {"input_tokens": usage_in, "output_tokens": usage_out},
    }

    RESULTS.mkdir(parents=True, exist_ok=True)
    with (RESULTS / f"{args.name}.jsonl").open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (RESULTS / f"{args.name}_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
