"""v3 오류의 원인을 세 가지로 나눈다.

1) 학습 데이터가 정답을 지지하는 오류: train에서 같은 표면 문자열이 정답 유형으로 주로 라벨링됨 -> 모델이 더 잘할 수 있음
2) 라벨 불일치 의심: train에서 같은 표면 문자열이 예측 유형으로 주로 라벨링됨 -> 정답이 소수 관례일 가능성
3) 근거 없음: train에 같은 표면 문자열이 없거나 판단이 애매함

train 셋의 "표면 문자열 -> 유형 빈도"만 쓰므로, 문맥을 보는 모델의 능력과는 별개의 근사치다.
경계 오류는 정답 span 텍스트와 예측 span 텍스트가 train에서 각각 얼마나 쓰였는지로 같은 방식으로 본다.

사용: venv/bin/python experiments/week1/llm_assignment/fewner/analyze_causes.py --name dev_v3
"""

import argparse
import collections
import json
from pathlib import Path

from prepare_data import load_split

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent / "results" / "fewner"


def build_index(rows):
    """표면 문자열 -> 유형 빈도, 그리고 문자열 빈도."""
    by_text_type = collections.defaultdict(collections.Counter)
    for r in rows:
        for e in r["entities"]:
            by_text_type[e["text"]][e["type"]] += 1
    return by_text_type


def classify_type_conflict(text, gold_ty, pred_ty, index):
    c = index.get(text)
    if not c:
        return "근거 없음 (train에 없음)"
    g, p = c.get(gold_ty, 0), c.get(pred_ty, 0)
    if g > p:
        return "학습 데이터가 정답 지지"
    if p > g:
        return "라벨 불일치 의심 (train은 예측 유형 쪽)"
    return "근거 없음 (동률)"


def classify_boundary(gold_text, pred_text, index):
    g = sum(index.get(gold_text, {}).values())
    p = sum(index.get(pred_text, {}).values())
    if g == 0 and p == 0:
        return "근거 없음 (train에 두 표현 모두 없음)"
    if g > p:
        return "학습 데이터가 정답 경계 지지"
    if p > g:
        return "라벨 불일치 의심 (train은 예측 경계 쪽)"
    return "근거 없음 (동률)"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    args = ap.parse_args()

    train = load_split("train")
    index = build_index(train)
    rows = [json.loads(l) for l in (RESULTS / f"{args.name}.jsonl").read_text(encoding="utf-8").splitlines()]
    dev = {json.loads(l)["id"]: json.loads(l) for l in (HERE / "data" / "dev.jsonl").read_text(encoding="utf-8").splitlines()}

    stats = collections.Counter()
    examples = collections.defaultdict(list)

    # 1) 정답 개체 중 train 최빈 유형과 정답이 다른 비율 (라벨 일관성의 근사치)
    gold_total = gold_minor = gold_unseen = 0
    for ent_text, ty in [(e["text"], e["type"]) for r in dev.values() for e in r["entities"]]:
        c = index.get(ent_text)
        gold_total += 1
        if not c:
            gold_unseen += 1
            continue
        if c.most_common(1)[0][0] != ty:
            gold_minor += 1

    # 2) 오류 분류
    for r in rows:
        toks = dev[r["id"]]["tokens"]
        text = " ".join(toks)
        gold = {(s, t): ty for s, t, ty in r["gold"]}
        pred = {(s, t): ty for s, t, ty in r["pred"]}

        for k in set(gold) & set(pred):  # 경계 일치, 유형 불일치
            if gold[k] != pred[k]:
                gt = " ".join(toks[k[0]:k[1]])
                cause = classify_type_conflict(gt, gold[k], pred[k], index)
                stats[("유형", cause)] += 1
                examples[("유형", cause)].append(f"{gt} : 정답 {gold[k]} / 예측 {pred[k]}")

        for k in set(gold) - set(pred):  # 정답은 있는데 예측에 없는 것 (경계 불일치 포함 여부 확인)
            gt = " ".join(toks[k[0]:k[1]])
            overlap = [pk for pk in pred if pk[0] < k[1] and k[0] < pk[1]]
            if overlap:
                pk = overlap[0]
                pt = " ".join(toks[pk[0]:pk[1]])
                cause = classify_boundary(gt, pt, index)
                stats[("경계", cause)] += 1
                examples[("경계", cause)].append(f"정답 '{gt}' / 예측 '{pt}' : 정답 {gold[k]}")
            else:
                stats[("놓침", "예측 없음")] += 1

        for k in set(pred) - set(gold):  # 예측했는데 정답에 없는 것
            if any(gk[0] < k[1] and k[0] < gk[1] for gk in gold):
                continue  # 경계 오류로 이미 셈
            pt = " ".join(toks[k[0]:k[1]])
            stats[("잘못 냄", "정답에 겹치는 개체 없음")] += 1
            examples[("잘못 냄", "정답에 겹치는 개체 없음")].append(f"{pt} : 예측 {pred[k]}")

    lines = [f"# 원인 재분석: {args.name}", ""]
    lines.append("## 정답 개체의 라벨 일관성 (train 최빈 유형과 비교)")
    lines.append(f"- dev 정답 개체 {gold_total}건 중 train에서 같은 표면 문자열이 없는 것: {gold_unseen}건")
    seen = gold_total - gold_unseen
    lines.append(f"- 같은 문자열이 train에 있는데 최빈 유형이 정답과 다른 것: {gold_minor}건 ({gold_minor / seen:.1%} of seen)" if seen else "- 비교 가능 건 없음")
    lines.append("")
    lines.append("## 오류 원인 분류")
    lines.append("| 종류 | 원인 | 건수 |")
    lines.append("|---|---|---|")
    for (kind, cause), n in sorted(stats.items(), key=lambda kv: (kv[0][0], -kv[1])):
        lines.append(f"| {kind} | {cause} | {n} |")
    lines.append("")
    for key, exs in examples.items():
        lines.append(f"## 예시: {key[0]} / {key[1]}")
        for ex in exs[:6]:
            lines.append(f"- {ex}")
        lines.append("")

    out = RESULTS / f"{args.name}_causes.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:20]))
    print(f"\n전체 리포트: {out}")


if __name__ == "__main__":
    main()
