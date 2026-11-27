"""태스크별 평가 결과를 엑셀 파일 하나로 내보낸다.

입력: eval/results/cls_results.csv, extract_results.csv, score_results.csv
출력: eval/results/eval_results.xlsx
시트: 요약(태스크별 주요 지표), 분류, 추출, 스코어링, 개선 히스토리(세 태스크를 시간순으로 합친 것)
"""

import csv
import datetime as dt
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

RESULTS = Path(__file__).resolve().parent / "results"
OUT = RESULTS / "eval_results.xlsx"

TASKS = [
    # (태스크, 파일, 주요 지표 열 (표시 이름, 원래 열 이름))
    ("분류", "cls_results.csv", [("정확도", "accuracy"), ("macro F1", "macro_f1")]),
    ("추출", "extract_results.csv", [("필드 정확도", "field_accuracy"), ("strict F1", "strict_f1"), ("있음/없음 F1", "presence_f1")]),
    ("스코어링", "score_results.csv", [("계획 완성도 정확도", "acc_계획완성도"), ("운영 위험 정확도", "acc_운영위험"), ("macro F1", "f1_macro")]),
]
HEADER_FILL = PatternFill("solid", fgColor="DCEBE6")
HEADER_FONT = Font(bold=True)


def read_rows(name: str) -> list[dict]:
    path = RESULTS / name
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_table(ws, headers: list[str], rows: list[list]) -> None:
    ws.append(headers)
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    for row in rows:
        ws.append(row)
    ws.freeze_panes = "A2"
    for idx, header in enumerate(headers, 1):
        width = max([len(str(header))] + [len(str(r[idx - 1])) for r in rows if len(r) >= idx]) if rows else len(str(header))
        ws.column_dimensions[get_column_letter(idx)].width = min(max(10, width + 2), 60)
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)


def main() -> None:
    wb = Workbook()
    summary = wb.active
    summary.title = "요약"

    summary_rows = []
    per_task = {}
    for task, filename, metrics in TASKS:
        rows = read_rows(filename)
        per_task[task] = rows
        for r in rows:
            values = [r.get(col, "") for _, col in metrics]
            summary_rows.append([task, r.get("date", ""), r.get("time", ""), r.get("name", ""), r.get("n", ""),
                                 *values, r.get("changes", ""), r.get("run_id", "")])
    max_metrics = max(len(m) for _, _, m in TASKS)
    headers = ["태스크", "날짜", "시간", "실험", "문항 수"] + ["지표 %d" % (i + 1) for i in range(max_metrics)] + ["변경 사항", "실험 ID"]
    # 지표 열 이름은 태스크마다 다르므로 행 앞에 지표 이름을 붙여 표현한다.
    readable = []
    for task, filename, metrics in TASKS:
        for r in per_task[task]:
            cells = []
            for label, col in metrics:
                cells.append(f"{label}: {r.get(col, '')}")
            cells += [""] * (max_metrics - len(metrics))
            readable.append([task, r.get("date", ""), r.get("time", ""), r.get("name", ""), r.get("n", ""),
                             *cells, r.get("changes", ""), r.get("run_id", "")])
    write_table(summary, headers, readable)

    for task, filename, _ in TASKS:
        rows = per_task[task]
        if not rows:
            continue
        ws = wb.create_sheet(task if task != "스코어링" else "스코어링")
        keys = list(rows[0].keys())
        write_table(ws, keys, [[r.get(k, "") for k in keys] for r in rows])

    history = wb.create_sheet("개선 히스토리")
    timeline = []
    for task, _, _ in TASKS:
        for r in per_task[task]:
            timeline.append((f"{r.get('date', '')} {r.get('time', '')}", task, r))
    timeline.sort(key=lambda x: x[0])
    write_table(history, ["시각", "태스크", "실험", "문항 수", "변경 사항", "실험 ID"],
                [[ts, task, r.get("name", ""), r.get("n", ""), r.get("changes", ""), r.get("run_id", "")]
                 for ts, task, r in timeline])

    perf_rows = read_rows("perf_results.csv")
    if perf_rows:
        ws = wb.create_sheet("성능 비교")
        keys = list(perf_rows[0].keys())
        write_table(ws, keys, [[r.get(k, "") for k in keys] for r in perf_rows])

    RESULTS.mkdir(exist_ok=True)
    wb.save(OUT)
    print(f"저장: {OUT} ({dt.datetime.now():%Y-%m-%d %H:%M})")
    for task, _, _ in TASKS:
        print(f"  {task}: {len(per_task[task])}행")


if __name__ == "__main__":
    main()
