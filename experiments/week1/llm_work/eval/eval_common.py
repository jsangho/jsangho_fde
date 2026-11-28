"""평가 스크립트 공통: 호출 기록(응답 시간, 토큰), effort 설정, 성능 요약 CSV.

Tracker는 Anthropic 클라이언트를 감싸서 messages.create 호출마다 시간과 토큰을 기록한다.
모듈 코드는 그대로 두고, 평가 스크립트가 클라이언트 대신 Tracker를 넘긴다.
effort를 지정하면 output_config.effort로 넣어 준다. 지정하지 않으면 모듈 기본값을 쓴다.
(temperature는 claude-haiku-5-5 API가 거부하므로 쓰지 않는다.)

비용: 단가는 여기서 정하지 않는다(PRICE_PER_MTOK). 단가를 채우기 전까지는 토큰 수로 비용을 비교한다.
"""

import csv
import datetime as dt
import time
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
RESULTS_DIR = EVAL_DIR / "results"
PERF_CSV = RESULTS_DIR / "perf_results.csv"

# 단가 (USD per 1M tokens). 확인된 값이 없으면 None으로 두고, 비용은 계산하지 않는다.
# 2026-11 공식 가격 페이지 검색 결과 기준 (https://platform.claude.com/docs/en/about-claude/pricing).
# 프롬프트 100K 토큰 이하 기준. 실제 청구 단가는 공용 API 계정 설정에 따라 다를 수 있다.
PRICE_PER_MTOK = {"input": 0.10, "output": 0.50}

PERF_FIELDS = [
    "date", "time", "run_id", "name", "dataset", "module", "effort", "n", "quality",
    "calls", "avg_latency_ms", "total_latency_s", "input_tokens", "output_tokens",
    "cache_read_tokens", "cache_write_tokens", "tokens_per_item", "est_cost_usd", "changes",
]


class _Messages:
    def __init__(self, tracker):
        self._tracker = tracker

    def create(self, **kwargs):
        if self._tracker.temperature is not None:
            oc = dict(kwargs.get("output_config") or {})
            oc.setdefault("effort", self._tracker.temperature)
            kwargs["output_config"] = oc
        t0 = time.perf_counter()
        resp = self._tracker.client.messages.create(**kwargs)
        ms = (time.perf_counter() - t0) * 1000
        u = resp.usage
        self._tracker.calls.append({
            "ms": ms,
            "in": u.input_tokens or 0,
            "out": u.output_tokens or 0,
            "cache_read": getattr(u, "cache_read_input_tokens", 0) or 0,
            "cache_write": getattr(u, "cache_creation_input_tokens", 0) or 0,
        })
        return resp


class Tracker:
    """모듈 함수에 넘기는 클라이언트. messages.create 호출을 기록한다."""

    def __init__(self, client, temperature=None):
        self.client = client
        self.temperature = temperature  # 여기서는 effort 값
        self.calls = []
        self.messages = _Messages(self)


def pop_perf(rows: list[dict]) -> dict:
    """rows의 _perf 기록을 꺼내 합산한다. 반환한 dict의 값은 실험 한 번의 성능 요약이다."""
    calls = []
    for r in rows:
        calls.extend(r.pop("_perf", []))
    n = len(rows)
    total_ms = sum(c["ms"] for c in calls)
    in_tok = sum(c["in"] for c in calls)
    out_tok = sum(c["out"] for c in calls)
    cost = None
    if PRICE_PER_MTOK["input"] is not None and PRICE_PER_MTOK["output"] is not None:
        cost = (in_tok * PRICE_PER_MTOK["input"] + out_tok * PRICE_PER_MTOK["output"]) / 1_000_000
    return {
        "calls": len(calls),
        "avg_latency_ms": total_ms / len(calls) if calls else 0.0,
        "total_latency_s": total_ms / 1000,
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "cache_read_tokens": sum(c["cache_read"] for c in calls),
        "cache_write_tokens": sum(c["cache_write"] for c in calls),
        "tokens_per_item": (in_tok + out_tok) / n if n else 0.0,
        "est_cost_usd": cost,
    }


def append_perf(run_id: str, name: str, dataset: str, module: str, temperature, n: int,
                quality: str, perf: dict, changes: str) -> None:
    RESULTS_DIR.mkdir(exist_ok=True)
    now = dt.datetime.now()
    row = {
        "date": now.strftime("%Y-%m-%d"), "time": now.strftime("%H:%M:%S"), "run_id": run_id,
        "name": name, "dataset": dataset, "module": module,
        "effort": "기본" if temperature is None else temperature, "n": n, "quality": quality,
        "calls": perf["calls"],
        "avg_latency_ms": f"{perf['avg_latency_ms']:.1f}",
        "total_latency_s": f"{perf['total_latency_s']:.1f}",
        "input_tokens": perf["input_tokens"], "output_tokens": perf["output_tokens"],
        "cache_read_tokens": perf["cache_read_tokens"], "cache_write_tokens": perf["cache_write_tokens"],
        "tokens_per_item": f"{perf['tokens_per_item']:.1f}",
        "est_cost_usd": "" if perf["est_cost_usd"] is None else f"{perf['est_cost_usd']:.4f}",
        "changes": changes,
    }
    is_new = not PERF_CSV.exists()
    with PERF_CSV.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=PERF_FIELDS)
        if is_new:
            w.writeheader()
        w.writerow(row)


def tracked_predict(predict_one, client, module, item: dict, temperature=None) -> dict:
    """predict_one을 Tracker와 함께 실행하고, 이 항목의 호출 기록을 행의 _perf에 붙인다."""
    tracker = Tracker(client, temperature)
    row = predict_one(tracker, module, item)
    row["_perf"] = tracker.calls
    return row
