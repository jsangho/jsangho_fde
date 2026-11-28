"""run_fewner.py 결과(results/fewner/<name>.jsonl)의 오류를 유형별로 집계한다.

사용: venv/bin/python experiments/week1/llm_assignment/fewner/analyze_errors.py --name dev_v2
출력: 콘솔 요약 + results/fewner/<name>_errors.md
"""

import argparse
import collections
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent / "results" / "fewner"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--examples", type=int, default=3, help="유형 쌍마다 보여 줄 문장 수")
    args = ap.parse_args()

    rows = [json.loads(l) for l in (RESULTS / f"{args.name}.jsonl").read_text(encoding="utf-8").splitlines()]
    data = {json.loads(l)["id"]: json.loads(l) for l in (HERE / "data" / "dev.jsonl").read_text(encoding="utf-8").splitlines()}

    conf = collections.defaultdict(list)   # (gold, pred) 유형 혼동 (경계 일치)
    fn_by = collections.defaultdict(list)  # 정답 유형별 놓친 개체
    fp_by = collections.defaultdict(list)  # 예측 유형별 잘못 낸 개체
    bound_wrong = collections.defaultdict(list)  # 경계만 틀린 경우 (유형 무관)

    for r in rows:
        toks = data[r["id"]]["tokens"]
        text = " ".join(toks)
        gold = {(s, t): ty for s, t, ty in r["gold"]}
        pred = {(s, t): ty for s, t, ty in r["pred"]}
        for k in set(gold) & set(pred):
            if gold[k] != pred[k]:
                conf[(gold[k], pred[k])].append((text, " ".join(toks[k[0]:k[1]])))
        for k in set(gold) - set(pred):
            fn_by[gold[k]].append((text, " ".join(toks[k[0]:k[1]])))
        for k in set(pred) - set(gold):
            fp_by[pred[k]].append((text, " ".join(toks[k[0]:k[1]])))
        # 같은 문장에서 경계만 어긋난 쌍 (정답 span과 겹치는데 경계가 다른 예측)
        for pk, pty in pred.items():
            if pk in gold:
                continue
            for gk, gty in gold.items():
                if gk not in pred and gk[0] < pk[1] and pk[0] < gk[1]:
                    bound_wrong[(gty, pty)].append((text, f"정답 '{' '.join(toks[gk[0]:gk[1]])}' / 예측 '{' '.join(toks[pk[0]:pk[1]])}'"))
                    break

    lines = [f"# 오류 분석: {args.name}", ""]
    total_conf = sum(len(v) for v in conf.values())
    total_fn = sum(len(v) for v in fn_by.values())
    total_fp = sum(len(v) for v in fp_by.values())
    total_bw = sum(len(v) for v in bound_wrong.values())
    lines += [f"- 유형 혼동(경계 같고 유형 다름): {total_conf}건",
              f"- 놓침 FN: {total_fn}건, 잘못 낸 FP: {total_fp}건",
              f"- 경계가 어긋난 개체: {total_bw}건", ""]

    def section(title, items, n_show):
        lines.append(f"## {title}")
        for key, examples in sorted(items.items(), key=lambda kv: -len(kv[1])):
            lines.append(f"### {key} ({len(examples)}건)")
            for text, span in examples[:args.examples]:
                lines.append(f"- `{span}` — {text[:160]}")
        lines.append("")

    section("유형 혼동 (정답 → 예측)", conf, args.examples)
    section("경계 어긋남 (정답 유형 → 예측 유형)", bound_wrong, args.examples)
    lines.append("## 정답 유형별 놓침 (FN) 상위")
    for ty, ex in sorted(fn_by.items(), key=lambda kv: -len(kv[1]))[:15]:
        lines.append(f"- {ty}: {len(ex)}건 (예: {', '.join(repr(s) for _, s in ex[:4])})")
    lines.append("")
    lines.append("## 예측 유형별 오답 (FP) 상위")
    for ty, ex in sorted(fp_by.items(), key=lambda kv: -len(kv[1]))[:15]:
        lines.append(f"- {ty}: {len(ex)}건 (예: {', '.join(repr(s) for _, s in ex[:4])})")

    out = RESULTS / f"{args.name}_errors.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:12]))
    print(f"\n전체 리포트: {out}")


if __name__ == "__main__":
    main()
