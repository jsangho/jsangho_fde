"""llm_work 평가 결과를 사이트 평가 페이지용 표 조각으로 만든다.

입력: eval/runs_cls, eval/runs_extract, eval/runs_score 의 run_meta.json, 쟁점 세트 예측 파일
출력: eval/results/report_body.html (backend/app.py /event/evaluation 이 읽는다. API 호출 없음)
실행: venv/bin/python experiments/week1/llm_work/eval/gen/build_report.py

표시 규칙
- 실행 이름 대신 run_meta의 changes(무엇을 추가·변경했는지)를 쓴다.
- 정확도는 같은 데이터 세트에서 바로 이전 실행과 비교해 올랐으면 초록, 내려갔으면 빨강, 같으면 회색으로 칠한다.
- 쟁점 세트(cls_contested30)는 정답 하나가 아니라 허용 목록 안에 있는지로 정확도를 계산한다.
"""

import csv
import html
import json
import re
from collections import defaultdict
from pathlib import Path

EVAL = Path(__file__).resolve().parent.parent
OUT = EVAL / "results" / "report_body.html"

SET_NAMES = {
    "cls_tiered200.jsonl": "기본 세트 (187건)",
    "cls_hard_mixed30.jsonl": "어려운 세트 (120건)",
    "cls_boundary90.jsonl": "경계 사례 (90건)",
    "cls_hard45.jsonl": "2차 경계 (45건)",
    "cls_contested30.jsonl": "쟁점 (30건, 허용 목록 기준)",
    "cls_new300.jsonl": "분류 새 300건 (검증)",
    "extract_new300.jsonl": "추출 새 300건 (검증)",
    "scoring_new300.jsonl": "채점 새 300건 (검증)",
    "cls_eval.jsonl": "초기 평가 세트",
    "cls_heldout.jsonl": "검증 세트",
    "cls_mixed_rule.jsonl": "혼합 규칙 세트",
    "extract_fresh60b.jsonl": "추출 fresh60b (60건)",
    "extract_fresh64.jsonl": "추출 fresh64 (64건)",
    "extract_verify65.jsonl": "추출 verify65",
    "extract_hard120.jsonl": "추출 hard120",
    "extract_new110.jsonl": "추출 new110",
    "extract_eval.jsonl": "추출 기준 세트 (139건)",
    "extract_heldout.jsonl": "추출 검증 세트",
    "scoring_tiered200.jsonl": "채점 기본 (200건)",
    "scoring_hard90.jsonl": "채점 어려운 세트 (90건)",
    "scoring_hard150.jsonl": "채점 어려운 세트 (150건)",
    "scoring_eval.jsonl": "채점 초기 세트",
    "scoring_heldout.jsonl": "채점 검증 세트",
}


def load_meta(folder: str):
    rows = []
    for p in sorted((EVAL / folder).glob("*/run_meta.json")):
        m = json.loads(p.read_text(encoding="utf-8"))
        m["_dir"] = p.parent.name
        m["_path"] = p.parent
        rows.append(m)
    return rows


def set_name(data: str) -> str:
    return SET_NAMES.get(data, data or "-")


def esc(x) -> str:
    return "" if x is None else html.escape(str(x))


def f3(x) -> str:
    return "" if x is None else f"{x:.3f}"


def delta_cell(cur, prev) -> tuple[str, str]:
    """(css class, 표시 문자열). 이전 실행이 없으면 기준으로 표시한다."""
    if cur is None or prev is None:
        return "", "기준"
    d = cur - prev
    if abs(d) < 1e-9:
        return "same", "0.000"
    if d > 0:
        return "up", f"+{d:.3f}"
    return "down", f"{d:.3f}"


def color_cell(value, css: str) -> str:
    return f'<td class="{css}">{f3(value)}</td>' if css else f"<td>{f3(value)}</td>"


def add_deltas(runs):
    """runs: 이미 정렬된 목록. 같은 data 안에서 바로 앞 실행과 비교해 _acc_cls, _delta를 붙인다."""
    last = {}
    for r in runs:
        key = r.get("data")
        prev = last.get(key)
        cur = r["_acc"]
        css, text = delta_cell(cur, prev["_acc"] if prev else None)
        r["_acc_cls"] = css
        r["_delta"] = text
        last[key] = r
    return runs


# ---------- 분류 ----------

def contested_allowed():
    rows = {}
    for line in (EVAL / "cls_contested30.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        rows[r["id"]] = r
    return rows


_CLS_GOLD = {}


def _cls_gold(data: str):
    """현재 정답 파일에서 문항별 정답을 읽는다. exclude 표시된 문항은 측정에서 뺀다."""
    if data not in _CLS_GOLD:
        gold, excl = {}, set()
        path = EVAL / data
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                r = json.loads(line)
                gold[r["id"]] = r.get("answer")
                if r.get("exclude"):
                    excl.add(r["id"])
        _CLS_GOLD[data] = (gold, excl)
    return _CLS_GOLD[data]


def cls_runs():
    allowed = contested_allowed()
    out = []
    for m in load_meta("runs_cls"):
        data = m.get("data", "")
        pred = m["_path"] / "predictions.csv"
        if not pred.exists():
            continue
        gold, excl = _cls_gold(data)
        ok = n = 0
        picks = {}
        with pred.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["id"] in excl:
                    continue
                n += 1
                if data == "cls_contested30.jsonl":
                    good = r["predicted"] in allowed[r["id"]]["allowed"]
                else:
                    good = r["predicted"] == gold.get(r["id"], r["answer"])
                ok += good
                picks.setdefault(r["id"], []).append(r["predicted"])
        m["_acc"] = ok / n if n else None
        m["_n"] = n
        m["_picks"] = picks
        m["_criterion"] = "허용 목록" if data == "cls_contested30.jsonl" else "정답"
        out.append(m)
    out.sort(key=lambda r: (r.get("data", ""), r.get("date", ""), r.get("time", ""), r["_dir"]))
    return add_deltas(out)


def cls_table(runs) -> str:
    head = ["모듈", "세트", "날짜", "변경 내용", "건수", "정확도", "이전 대비", "기준"]
    body = []
    for r in runs:
        body.append(
            "<tr>"
            f"<td>{esc(r.get('module', ''))}</td>"
            f"<td>{esc(set_name(r.get('data', '')))}</td>"
            f"<td>{esc(r.get('date', ''))} {esc(r.get('time', ''))}</td>"
            f"<td>{esc(r.get('changes', '') or '(기록 없음)')}</td>"
            f"<td>{r['_n']}</td>"
            + color_cell(r["_acc"], r["_acc_cls"]) +
            f'<td class="{r["_acc_cls"]}">{esc(r["_delta"])}</td>'
            f"<td>{esc(r['_criterion'])}</td>"
            "</tr>"
        )
    return table_html(head, body)


def stability_table(runs) -> str:
    """쟁점 세트: 같은 모듈의 실행들에서 답이 바뀐 문항."""
    counts = defaultdict(int)
    rows_by_mod = defaultdict(lambda: defaultdict(list))
    for r in runs:
        if r.get("data") != "cls_contested30.jsonl":
            continue
        mod = r.get("module", "")
        counts[mod] += 1
        for item, ps in r["_picks"].items():
            rows_by_mod[mod][item].extend(ps)
    body = []
    for mod in sorted(rows_by_mod):
        items = rows_by_mod[mod]
        unstable = sorted(i for i, ps in items.items() if len(set(ps)) > 1)
        body.append(
            "<tr>"
            f"<td>{esc(mod)}</td>"
            f"<td>{counts[mod]}</td>"
            f"<td>{len(unstable)}</td>"
            f"<td>{esc(', '.join(unstable)) or '없음'}</td>"
            "</tr>"
        )
    return table_html(["모듈", "실행 수", "불안정 문항 수", "불안정 문항"], body)


# ---------- 추출 ----------

def extract_runs():
    out = []
    for m in load_meta("runs_extract"):
        x = m.get("metrics", {})
        m["_acc"] = x.get("field_accuracy")
        m["_n"] = x.get("n")
        m["_by"] = x.get("field_accuracy_by_field", {})
        out.append(m)
    out.sort(key=lambda r: (r.get("data", ""), r.get("date", ""), r.get("time", ""), r["_dir"]))
    return add_deltas(out)


def extract_table(runs) -> str:
    head = ["모듈", "세트", "날짜", "변경 내용", "건수", "필드 정확도", "이전 대비", "장비 정확도"]
    body = []
    for r in runs:
        body.append(
            "<tr>"
            f"<td>{esc(r.get('module', ''))}</td>"
            f"<td>{esc(set_name(r.get('data', '')))}</td>"
            f"<td>{esc(r.get('date', ''))} {esc(r.get('time', ''))}</td>"
            f"<td>{esc(r.get('changes', '') or '(기록 없음)')}</td>"
            f"<td>{r['_n']}</td>"
            + color_cell(r["_acc"], r["_acc_cls"]) +
            f'<td class="{r["_acc_cls"]}">{esc(r["_delta"])}</td>'
            f"<td>{f3(r['_by'].get('장비'))}</td>"
            "</tr>"
        )
    return table_html(head, body)


# ---------- 채점 ----------

def _macro_f1(golds, preds):
    labels = sorted(set(golds) | set(preds))
    scores = []
    for c in labels:
        tp = sum(g == c and p == c for g, p in zip(golds, preds))
        fp = sum(g != c and p == c for g, p in zip(golds, preds))
        fn = sum(g == c and p != c for g, p in zip(golds, preds))
        pr = tp / (tp + fp) if tp + fp else 0.0
        rc = tp / (tp + fn) if tp + fn else 0.0
        scores.append(2 * pr * rc / (pr + rc) if pr + rc else 0.0)
    return sum(scores) / len(scores) if scores else None


_SCORE_GOLD_CACHE = {}


def _score_gold(data: str):
    """현재 정답 파일(data)에서 문항별 정답을 읽는다. 정답을 고쳐도 다시 계산하면 반영된다."""
    if data not in _SCORE_GOLD_CACHE:
        gold = {}
        path = EVAL / data
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                r = json.loads(line)
                gold[r["id"]] = r["answer"]
        _SCORE_GOLD_CACHE[data] = gold
    return _SCORE_GOLD_CACHE[data]


def score_runs():
    """채점 값은 실행 당시 기록 대신 예측 파일과 현재 정답으로 다시 계산한다(정답을 고쳐도 같은 기준으로 비교하기 위해)."""
    out = []
    for m in load_meta("runs_score"):
        gold = _score_gold(m.get("data", ""))
        pred_path = m["_path"] / "predictions.csv"
        f1 = None
        plan = risk = None
        if pred_path.exists() and gold:
            rows = [r for r in csv.DictReader(pred_path.open(encoding="utf-8")) if r["id"] in gold]
            if rows:
                per = {}
                for dim in ["계획완성도", "운영위험"]:
                    g = [gold[r["id"]][dim] for r in rows]
                    pr = [int(r["pred_" + dim]) for r in rows]
                    per[dim] = (_macro_f1(g, pr), sum(a == b for a, b in zip(g, pr)) / len(g))
                f1 = (per["계획완성도"][0] + per["운영위험"][0]) / 2
                plan, risk = per["계획완성도"][1], per["운영위험"][1]
                m["_n"] = len(rows)
        if f1 is None:
            x = m.get("metrics", {})
            f1 = x.get("f1_macro")
            plan = (x.get("계획완성도") or {}).get("accuracy")
            risk = (x.get("운영위험") or {}).get("accuracy")
            m["_n"] = x.get("n")
        m["_acc"] = f1
        m["_plan"] = plan
        m["_risk"] = risk
        out.append(m)
    out.sort(key=lambda r: (r.get("data", ""), r.get("date", ""), r.get("time", ""), r["_dir"]))
    return add_deltas(out)


def score_table(runs) -> str:
    head = ["모듈", "세트", "날짜", "변경 내용", "건수", "macro F1", "이전 대비", "계획 완성도", "운영 위험"]
    body = []
    for r in runs:
        body.append(
            "<tr>"
            f"<td>{esc(r.get('module', ''))}</td>"
            f"<td>{esc(set_name(r.get('data', '')))}</td>"
            f"<td>{esc(r.get('date', ''))} {esc(r.get('time', ''))}</td>"
            f"<td>{esc(r.get('changes', '') or '(기록 없음)')}</td>"
            f"<td>{r['_n']}</td>"
            + color_cell(r["_acc"], r["_acc_cls"]) +
            f'<td class="{r["_acc_cls"]}">{esc(r["_delta"])}</td>'
            f"<td>{f3(r['_plan'])}</td>"
            f"<td>{f3(r['_risk'])}</td>"
            "</tr>"
        )
    return table_html(head, body)


# ---------- 공통 ----------

def table_html(headers, body_rows) -> str:
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = "".join(body_rows) or f'<tr><td colspan="{len(headers)}">결과 없음</td></tr>'
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def module_key(module: str):
    """모듈 이름을 버전 순서로 바꾼다. llm_cls(기준)=v1, _v2 등은 그 번호, abl_* 실험은 기준(v1) 바로 뒤.
    _json 같은 출력 방식 변형은 같은 버전 안에서 뒤로 보낸다."""
    m = re.search(r"_v(\d+)", module or "")
    ver = int(m.group(1)) if m else 1
    sub = 0
    if "abl_" in (module or ""):
        sub = 1
    if "json" in (module or ""):
        sub = 2
    return (ver, sub, module or "")


def by_version(runs):
    """표 표시용: 모듈 버전 순(맨 앞 열), 같은 모듈 안에서는 세트 순, 날짜·시간 순.
    '이전 대비'는 여전히 같은 세트의 시간상 바로 앞 실행과 비교한 값이다."""
    order = {name: i for i, name in enumerate(SET_NAMES)}
    return sorted(runs, key=lambda r: (module_key(r.get("module", "")),
                                       order.get(r.get("data", ""), 999),
                                       r.get("date", ""), r.get("time", ""), r["_dir"]))


# ---------- 요약: 버전 진행 매트릭스 ----------

SUMMARY_PLAN = [
    ("분류", "정확도 (허용 목록 또는 정답 기준, 반복 실행 평균). 색은 위 버전과 비교",
     ["llm_cls", "llm_cls_v2"],
     [("cls_hard_mixed30.jsonl", "어려운 세트 (120건)"),
      ("cls_boundary90.jsonl", "경계 사례 (90건)"),
      ("cls_hard45.jsonl", "2차 경계 (45건)"),
      ("cls_contested30.jsonl", "쟁점 (30건, 허용 목록)"),
      ("cls_new300.jsonl", "검증 세트 (새 300건)")],
     "cls", "mean"),
    ("추출", "필드 정확도 (세트별 가장 최근 실행). 색은 위 버전과 비교",
     ["llm_extract", "llm_extract_v2", "llm_extract_v3", "llm_extract_v4", "llm_extract_v5",
      "llm_extract_v6", "llm_extract_v7", "llm_extract_v8", "llm_extract_v9"],
     [("extract_eval.jsonl", "기준 세트 (139건)"),
      ("extract_hard120.jsonl", "hard120"),
      ("extract_fresh60b.jsonl", "fresh60b (60건)"),
      ("extract_fresh64.jsonl", "fresh64 (64건)"),
      ("extract_new300.jsonl", "검증 세트 (새 300건)")],
     "extract", "latest"),
    ("채점", "macro F1 (세트별 가장 최근 실행). 색은 위 버전과 비교",
     ["llm_scoring_plan_v1", "llm_scoring_plan_v2", "llm_scoring_plan_v3",
      "llm_scoring_plan_v4", "llm_scoring_plan_v5", "llm_scoring_plan_v6",
      "llm_scoring_plan_v7", "llm_scoring_plan_v8", "llm_scoring_plan_v9"],
     [("scoring_eval.jsonl", "기준 세트 (60건)"),
      ("scoring_holdout150.jsonl", "검증 세트 (150건)"),
      ("scoring_hard150.jsonl", "어려운 세트 (150건)"),
      ("scoring_hard90.jsonl", "어려운 세트 (90건)"),
      ("scoring_tiered200.jsonl", "기본 세트 (200건)"),
      ("scoring_new300.jsonl", "검증 세트 (새 300건)")],
     "score", "latest"),
]


# 현재 사용 중인 버전(docs/STATE.md 기준)과 채택 사유. 채택을 바꾸면 여기만 고친다.
ADOPTED = {
    "분류": ("llm_cls_v2",
             "채택 사유: 현재 운영 기준이자 기본 평가 명령의 프롬프트다. 경계 세트에서는 v1·abl과 차이가 1건 수준이었다. "
             "다만 10회 쟁점 세트에서 불안정 문항이 9건으로 abl_rules(3건)보다 많아, 교체 여부를 다시 검토할 필요가 있다."),
    "추출": ("llm_extract_v7",
             "채택 사유: 장비 정확도가 v4(0.64~0.68)보다 올랐고, v8·v9(장비 0.75, 0.90)는 v7보다 낮았다. "
             "sonnet으로 v7을 돌리면 장비 0.967~0.969로 더 높지만, 기본 모델은 haiku로 유지하는 정책이다."),
    "채점": ("llm_scoring_plan_v9",
             "채택 사유: 승인된 루브릭 v5의 기준을 그대로 두고, v8(승인된 결정 반영)에 항목별 확인 절차 문구만 더했다. "
             "정답 수정(sc-039, sc-033) 후 기준 세트는 0.960~0.968(3회), 검증 세트는 0.977로 v5(0.930)보다 높다. "
             "정답은 AI 판정과 제 규칙 기준이며 사람 검토가 없다."),
}


def summary_matrix(title, note, modules, cols, runs, mode) -> str:
    """행 = 모듈 버전(위에서 아래로 진행), 열 = 세트. 칸 값은 mode가 mean이면 반복 실행의 평균, latest면 가장 최근 실행.
    색은 같은 열에서 바로 위 버전과 비교한 것이다. 실행이 없는 칸은 —로 둔다."""
    groups = defaultdict(list)
    for r in runs:
        if r.get("_acc") is None:
            continue
        groups[(r.get("module", ""), r.get("data", ""))].append(
            ((r.get("date", ""), r.get("time", "")), r["_acc"]))
    value = {}
    for key, items in groups.items():
        items.sort()
        if mode == "mean":
            value[key] = sum(v for _, v in items) / len(items)
        else:
            value[key] = items[-1][1]
    prev = {}
    head = "".join(f"<th>{esc(label)}</th>" for _, label in cols)
    body = []
    adopted_mod = ADOPTED.get(title.split(" ")[0], ("", ""))[0]
    for mod in modules:
        badge = '<span class="badge">채택</span>' if mod == adopted_mod else ""
        row_cls = ' class="adopted"' if mod == adopted_mod else ""
        cells = [f"<td><b>{esc(mod)}</b> {badge}</td>"]
        for data, _ in cols:
            if (mod, data) not in value:
                cells.append("<td class='na'>—</td>")
                continue
            val = value[(mod, data)]
            css, text = delta_cell(val, prev.get(data))
            prev[data] = val
            cells.append(f'<td class="{css}">{f3(val)} <span class="d">{esc(text)}</span></td>')
        body.append(f"<tr{row_cls}>" + "".join(cells) + "</tr>")
    table = (f"<table><thead><tr><th>모듈</th>{head}</tr></thead>"
             f"<tbody>{''.join(body)}</tbody></table>")
    reason = ADOPTED.get(title.split(" ")[0], ("", ""))[1]
    reason_html = f'<p class="reason">{esc(reason)}</p>' if reason else ""
    return (f'<section class="panel rep summary"><h2>{esc(title)}</h2>'
            f'<p class="note">{esc(note)}</p>{table}{reason_html}</section>')


def summary_html(cls, ext, score) -> str:
    src = {"cls": cls, "extract": ext, "score": score}
    parts = []
    for title, note, modules, cols, key, mode in SUMMARY_PLAN:
        parts.append(summary_matrix(title, note, modules, cols, src[key], mode))
    return "".join(parts)


# ---------- 1) 세트 구성과 정답 출처 ----------

SET_ROWS = [
    # (세트, 건수, 만든 방법, 정답을 정한 방법, 사람 검토, 변경 이력)
    ("분류 기본 세트 (cls_tiered200)", "187",
     "작성 후 AI 판정(Sonnet)과 예측의 과반수로 확정", "AI 판정 + 과반수 (규칙 1·2)",
     "없음",
     "판단이 갈린 4문항 제외(규칙 3), clt-100 제외(사용자 지시), clt-143 복원"),
    ("분류 어려운 세트 (cls_hard_mixed30)", "120",
     "제가 작성한 혼합 문항", "작성 시 메모 기준",
     "없음", "변경 없음"),
    ("분류 경계 세트 (cls_boundary90)", "90",
     "제가 작성한 쌍별 경계 문항(공연-체험, 체험-판매, 공연-판매)", "CLS_LABEL_RULES 규칙 1·2",
     "없음", "bd-072 정답 공연 → 판매 수정 (정답 검토 후)"),
    ("분류 2차 경계 (cls_hard45)", "45",
     "표면 단어를 정답과 반대로 쓴 문항", "CLS_LABEL_RULES 규칙 1·2",
     "없음", "변경 없음"),
    ("분류 쟁점 (cls_contested30)", "30",
     "정답이 하나로 정해지지 않는 문항", "허용 목록(제가 정함, 여러 정답 허용)",
     "없음", "규칙 3(정할 수 없으면 제외)의 예외로 따로 측정"),
    ("추출 기준 (extract_eval)", "139",
     "초기 작성 세트", "정답 정리(일정 4건, 장비 기준 정리)",
     "없음", "ext-091 외 정답 차이 없음 확인 후 재채점"),
    ("추출 hard120 / new110", "120 / 110",
     "제가 작성한 어려운 문항", "작성자의 장비 판단 규칙",
     "없음", "v7 규칙은 이 세트들의 오류를 보고 만들었으므로 판단 기준으로 쓰지 않음"),
    ("추출 fresh64 / fresh60b", "64 / 60",
     "새로 작성한 검증용 세트", "작성자의 장비 판단 규칙",
     "없음", "v7 채택 판단에 쓴 세트 (규칙을 만든 뒤 새로 작성)"),
    ("채점 기본 세트 (scoring_tiered200)", "200",
     "작성 후 AI 검토(Sonnet, 루브릭 v5)", "AI 판정 + 과반수",
     "없음 (AI 검토 200건, 정답 변경 0건)", "sc-t195 정답 1 유지 (AI 불일치 1건)"),
    ("채점 어려운 세트 (scoring_hard90 / hard150)", "90 / 150",
     "생성 스크립트가 루브릭 규칙으로 정답을 계산", "코드 규칙 자동 계산",
     "없음", "hard150은 생성기 버그(기간 일시 세기, 외부 함정 문장 숫자) 수정 후 재실행"),
    ("분류 새 300건 (cls_new300)", "299",
     "Haiku가 어려운 패턴별로 10문항씩 생성 (시드 20261126, 중복 제거)", "생성 시 지정한 유형 (모델 검증 아님)",
     "없음", "호출 수를 늘려 210건에서 299건으로 확장"),
    ("추출 새 300건 (extract_new300)", "300",
     "슬롯 값을 먼저 정하고 문장을 만듦 (시드 20261126)", "슬롯 값에서 자동 계산",
     "없음", "최종 평가 전 생성, 개발에 사용하지 않음"),
    ("채점 새 300건 (scoring_new300)", "300",
     "항목별 상태를 먼저 정하고 문장을 만듦 (시드 20261126)", "루브릭 규칙을 코드로 적용",
     "없음", "승인 결정 반영: \"모임\"은 목적이 아님 (재생성 후 사용)"),
]


def sets_table() -> str:
    """분류·추출·채점 묶음 머리글을 두고, 사람 검토 열은 '없음'을 주의색으로 칠한다."""
    head = ["세트", "건수", "만든 방법", "정답을 정한 방법", "사람 검토", "변경 이력"]
    body = []
    group = None
    for r in SET_ROWS:
        name, count, how, truth, review, history = r
        g = name.split()[0]
        if g != group:
            group = g
            body.append(f'<tr class="group"><td colspan="{len(head)}">{esc(g)}</td></tr>')
        review_cls = ' class="warn"' if review.startswith("없음") else ""
        body.append(
            "<tr>"
            f"<td><b>{esc(name)}</b></td>"
            f'<td class="num">{esc(count)}</td>'
            f"<td>{esc(how)}</td>"
            f"<td>{esc(truth)}</td>"
            f"<td{review_cls}>{esc(review)}</td>"
            f"<td>{esc(history)}</td>"
            "</tr>"
        )
    return table_html(head, body).replace("<table>", '<table class="sets">', 1)


# ---------- 2) 틀린 문항 사례 ----------

REVIEWED = {
    # 정답 재검토 결과(docs/HISTORY.md 기록 기준). 확인되지 않은 문항은 "미검토"로 둔다.
    "bd-070": "정답 공연 유지, 모델 오류",
    "bd-072": "정답을 판매로 수정, 모델은 공연으로 읽음",
    "bd-073": "정답 공연 유지, 모델 오류",
}


def cls_gold():
    gold = {}
    for name in ["cls_boundary90.jsonl", "cls_hard45.jsonl", "cls_hard_mixed30.jsonl"]:
        for line in (EVAL / name).read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            gold[r["id"]] = (name, r["question"], {r["answer"]})
    for line in (EVAL / "cls_contested30.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        gold[r["id"]] = ("cls_contested30.jsonl", r["question"], set(r["allowed"]))
    return gold


def cls_error_rows(max_rows=20):
    gold = cls_gold()
    wrong = defaultdict(list)  # 문항 id -> [예측]
    runs_n = 0
    for m in load_meta("runs_cls"):
        if m.get("module") != "llm_cls_v2":
            continue
        pred = m["_path"] / "predictions.csv"
        if not pred.exists() or m.get("data") not in {
                "cls_boundary90.jsonl", "cls_hard45.jsonl", "cls_hard_mixed30.jsonl", "cls_contested30.jsonl"}:
            continue
        runs_n += 1
        with pred.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["id"] not in gold:
                    continue
                _, _, ok = gold[r["id"]][0], gold[r["id"]][1], gold[r["id"]][2]
                if r["predicted"] not in ok:
                    wrong[r["id"]].append(r["predicted"])
    rows = []
    for item, preds in sorted(wrong.items(), key=lambda kv: -len(kv[1]))[:max_rows]:
        setname, question, ok = gold[item]
        answer = "/".join(sorted(ok))
        top = max(set(preds), key=preds.count)
        verdict = REVIEWED.get(item, "미검토")
        rows.append([set_name(setname), item, question[:70] + ("…" if len(question) > 70 else ""),
                     answer, top, f"{len(preds)}/{runs_n}", verdict])
    return rows


def extract_error_rows(per_set=6):
    """추출 v7(haiku) 두 세트에서 틀린 필드를 정답과 예측으로 보여 준다. 근거 인용은 떼고 비교한다.
    세트마다 앞에서부터 per_set건만 싣는다."""
    run_sets = [("20261125-173024_fresh64_ext_v7", "extract_fresh64.jsonl"),
                ("20261125-173301_fresh60b_ext_v7", "extract_fresh60b.jsonl")]
    rows = []
    for run, data in run_sets:
        path = EVAL / "runs_extract" / run / "predictions.csv"
        if not path.exists():
            continue
        taken = 0
        for r in csv.DictReader(path.open(encoding="utf-8")):
            if taken >= per_set:
                break
            try:
                correct = json.loads(r["correct"])
                gold = json.loads(r["gold"])
                pred = json.loads(r["pred"])
            except (ValueError, KeyError):
                continue
            for field, ok in correct.items():
                if ok:
                    continue
                gp = re.sub(r"\s*\(근거:.*\)$", "", str(pred.get(field, "")))
                rows.append([set_name(data), r["id"], field, str(gold.get(field, "")), gp, "미검토"])
                taken += 1
                break
    return rows


def error_html() -> str:
    cls_rows = cls_error_rows()
    ext_rows = extract_error_rows()
    cls_table_html = table_html(
        ["세트", "문항", "문항 내용 (앞부분)", "정답", "모델 예측(최다)", "틀린 실행", "판단"],
        ["<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in cls_rows])
    ext_table_html = table_html(
        ["세트", "문항", "필드", "정답", "예측", "판단"],
        ["<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in ext_rows])
    return (
        '<section class="panel rep"><h2>틀린 문항 사례</h2>'
        '<p class="note">채택 버전(분류 v2, 추출 v7)이 틀린 문항입니다. 판단 열은 정답을 다시 본 결과만 적고, 나머지는 미검토입니다. 추출은 haiku 실행 두 개의 일부(최대 12건)입니다.</p>'
        '<h3 class="sub">분류 (llm_cls_v2)</h3>' + cls_table_html +
        '<h3 class="sub">추출 (llm_extract_v7, haiku)</h3>' + ext_table_html +
        '</section>')


def build() -> str:
    cls = cls_runs()
    sections = [
        ("분류",
         "같은 세트 안에서 바로 이전 실행과 비교한 정확도입니다. 쟁점 세트는 허용 목록(제가 정한 값, 사람 검토 없음) 기준입니다. 색: 초록 올라감, 빨강 내려감, 회색 같음.",
         cls_table(by_version(cls)) + "<h3 class='sub'>쟁점 세트 안정성 (같은 모듈을 여러 번 돌린 결과)</h3>" + stability_table(cls)),
        ("추출",
         "필드 정확도 기준입니다. 장비 정답은 제가 작성한 기준입니다.",
         extract_table(by_version(extract_runs()))),
        ("채점 (루브릭 v5)",
         "macro F1 기준입니다. 정답은 AI 판정 기준이며 사람 검토가 없습니다.",
         score_table(by_version(score_runs()))),
    ]
    detail = "".join(
        f'<section class="panel rep"><h2>{esc(t)}</h2>'
        + (f'<p class="note">{esc(n)}</p>' if n else "")
        + tbl + "</section>"
        for t, n, tbl in sections
    )
    summary = summary_html(cls, extract_runs(), score_runs())
    extra = (
        '<section class="panel rep"><h2>세트 구성과 정답 출처</h2>'
        '<p class="note">각 세트가 어떻게 만들어졌고 정답을 누가 정했는지입니다. 사람 검토는 어느 세트에도 없습니다.</p>'
        + sets_table() + "</section>"
    )
    return (summary + extra
            + '<details class="detail"><summary>상세 실행표 펼치기 (모든 실행, 변경 내용과 날짜 포함)</summary>'
            + detail + "</details>")


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(build(), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
