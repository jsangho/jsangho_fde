"""Kaggle 음식 배달 데이터(train.csv)에서 시간대별·날씨별 배달 시간 분포만 뽑는다 (부하 생성기 지연 분포 맞추기용).

원본은 data/ref/archive/train.csv (git에 넣지 않음). 결과 요약만 표준 출력과 data/ref/delivery_dist.json으로 낸다.
실행: ../../../venv/bin/python -I analyze_delivery_ref.py [CSV 경로]
"""
import csv
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "data" / "ref" / "archive" / "train.csv"
OUT = HERE / "data" / "ref" / "delivery_dist.json"


def q(xs, p):
    xs = sorted(xs)
    k = (len(xs) - 1) * p
    lo = int(k)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def summary(xs):
    return {"n": len(xs), "mean": round(st.mean(xs), 1), "p10": round(q(xs, .1), 1), "p50": round(q(xs, .5), 1),
            "p90": round(q(xs, .9), 1), "p95": round(q(xs, .95), 1), "over40": round(sum(x > 40 for x in xs) / len(xs), 3)}


rows, skipped = [], 0
with open(SRC, newline="") as f:
    for r in csv.DictReader(f):
        try:
            minutes = int(r["Time_taken(min)"].replace("(min)", "").strip())
            hour = int(r["Time_Orderd"].strip().split(":")[0])
        except (ValueError, KeyError, IndexError):
            skipped += 1
            continue
        weather = r["Weatherconditions"].replace("conditions", "").strip()
        if weather in ("", "NaN"):
            skipped += 1
            continue
        rows.append((hour, weather, minutes))

by_hour, by_weather, by_both = defaultdict(list), defaultdict(list), defaultdict(list)
BANDS = [("점심 11-14시", range(11, 15)), ("오후 15-16시", range(15, 17)), ("저녁 피크 17-21시", range(17, 22)),
         ("밤 22-23시", range(22, 24)), ("그 외 0-10시", range(0, 11))]
band_of = {h: name for name, hs in BANDS for h in hs}
for hour, weather, m in rows:
    by_hour[hour].append(m)
    by_weather[weather].append(m)
    by_both[(band_of[hour], weather)].append(m)

res = {
    "source": "Kaggle food delivery train.csv (원본은 커밋하지 않음)",
    "rows_used": len(rows), "rows_skipped": skipped,
    "all": summary([m for _, _, m in rows]),
    "by_hour": {h: summary(v) for h, v in sorted(by_hour.items())},
    "by_band": {name: summary([m for h, _, m in rows if band_of[h] == name]) for name, _ in BANDS},
    "by_weather": {w: summary(v) for w, v in sorted(by_weather.items(), key=lambda kv: st.mean(kv[1]))},
    "by_band_weather": {f"{b} · {w}": summary(v) for (b, w), v in sorted(by_both.items()) if len(v) >= 200},
}
OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1))
print(json.dumps({k: res[k] for k in ("rows_used", "rows_skipped", "all", "by_band", "by_weather")}, ensure_ascii=False, indent=1))
print("시간별:", {h: (s["n"], s["mean"]) for h, s in res["by_hour"].items()})
print("시간대×날씨 (평균, p90):", {k: (s["mean"], s["p90"]) for k, s in res["by_band_weather"].items()})
