"""행사 콜시트(일정표) 엑셀 만들기.

입력은 제안 상세(proposals_db.get_for_user의 결과)다. 추출된 값과 조건 검사 결과, 이력을 한 장에 정리한다.
추출값이 없으면 '없음'으로 적는다. 값을 지어내지 않는다.
"""

from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

FIELDS = ["장소", "일정", "인원", "예산", "장비"]
THIN = Side(style="thin", color="B9C2CC")
BORDER = Border(top=THIN, bottom=THIN, left=THIN, right=THIN)
HEAD_FILL = PatternFill("solid", fgColor="101820")
HEAD_FONT = Font(bold=True, color="FFFFFF")
ALERT_FILL = PatternFill("solid", fgColor="FBE3E0")
WARN_FILL = PatternFill("solid", fgColor="FBF0CF")
WRAP = Alignment(wrap_text=True, vertical="top")


def _header(ws, row: int, labels: list[str]) -> None:
    for col, text in enumerate(labels, start=1):
        c = ws.cell(row=row, column=col, value=text)
        c.fill, c.font, c.border, c.alignment = HEAD_FILL, HEAD_FONT, BORDER, WRAP


def _line(ws, row: int, values: list, fill=None) -> None:
    for col, v in enumerate(values, start=1):
        c = ws.cell(row=row, column=col, value=v)
        c.border, c.alignment = BORDER, WRAP
        if fill:
            c.fill = fill


def build(proposal: dict) -> bytes:
    """제안 상세 dict를 받아 콜시트 xlsx 바이트를 돌려준다."""
    result = proposal.get("result", {})
    extraction = result.get("extraction") or {}
    checks = result.get("checks") or []
    history = proposal.get("history") or []

    wb = Workbook()
    ws = wb.active
    ws.title = "콜시트"
    ws.column_dimensions["A"].width = 16
    ws.column_dimensions["B"].width = 60
    ws.column_dimensions["C"].width = 22

    ws["A1"] = f"행사 콜시트 · 제안 {proposal['id']}"
    ws["A1"].font = Font(bold=True, size=14)
    ws.merge_cells("A1:C1")

    row = 3
    _header(ws, row, ["항목", "내용", "비고"])
    row += 1
    info = [
        ("상태", proposal.get("status", "")),
        ("담당자", proposal.get("assignee") or "미지정"),
        ("분류", proposal.get("label") or "빈값"),
    ]
    for name, value in info:
        _line(ws, row, [name, value, ""])
        row += 1
    for field in FIELDS:
        value = extraction.get(field) or "없음"
        note = "추출값" if value != "없음" else "제안에 없음"
        _line(ws, row, [field, value, note])
        row += 1

    row += 1
    _header(ws, row, ["조건 검사", "내용", "구분"])
    row += 1
    if not checks:
        _line(ws, row, ["결과", "문제없이 조건을 맞춥니다. (또는 검사할 항목이 없습니다.)", ""])
        row += 1
    for c in checks:
        fill = ALERT_FILL if c.get("구분") == "위반" else WARN_FILL
        _line(ws, row, [c.get("항목", ""), c.get("내용", ""), c.get("구분", "")], fill=fill)
        row += 1

    row += 1
    _header(ws, row, ["제안 원문", "", ""])
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
    row += 1
    ws.cell(row=row, column=1, value=proposal.get("message", "")).alignment = WRAP
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
    ws.row_dimensions[row].height = max(30, 15 * (len(proposal.get("message", "")) // 60 + 1))
    row += 2

    _header(ws, row, ["이력", "내용", "시각"])
    row += 1
    from datetime import datetime

    for h in history:
        at = datetime.fromtimestamp(h["at"]).strftime("%Y-%m-%d %H:%M:%S")
        _line(ws, row, [h.get("kind", ""), h.get("detail", ""), at])
        row += 1

    ws.freeze_panes = "A4"
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_quote_xlsx(proposal: dict, quote: dict) -> bytes:
    """견적 초안 엑셀. 금액은 자원 관리 화면에 입력된 단가로 계산한 값이다. 확정 금액이 아니다."""
    wb = Workbook()
    ws = wb.active
    ws.title = "견적 초안"
    for col, width in zip("ABCDEF", (10, 22, 26, 10, 14, 16)):
        ws.column_dimensions[col].width = width

    ws["A1"] = f"견적 초안 · 제안 {proposal['id']}"
    ws["A1"].font = Font(bold=True, size=14)
    ws.merge_cells("A1:F1")
    if quote.get("sample_price"):
        ws["A2"] = "예시 단가 사용 중입니다. 실제 단가가 아니므로 실제 단가로 바꾼 뒤 발송하세요."
        ws["A2"].font = Font(bold=True, color="B42318")
    else:
        ws["A2"] = "부가세와 할인은 넣지 않았습니다. 단가는 자원 관리 화면에 입력된 값이며, 발송 전에 확인하세요."
        ws["A2"].font = Font(color="A86400")
    ws.merge_cells("A2:F2")
    ws["A3"] = f"제안 상태: {proposal.get('status', '')}"
    ws.merge_cells("A3:F3")

    row = 5
    _header(ws, row, ["구분", "항목", "내용", "수량", "단가 (원)", "금액 (원)"])
    row += 1
    for l in quote["lines"]:
        price = l["단가"]
        amount = l["금액"]
        _line(ws, row, [
            l["구분"], l["항목"], l["내용"], l["수량"],
            price if price is not None else "단가 없음",
            amount if amount is not None else "",
        ])
        for col in (4, 5, 6):
            ws.cell(row=row, column=col).alignment = Alignment(horizontal="right", vertical="top")
        ws.cell(row=row, column=5).number_format = "#,##0"
        ws.cell(row=row, column=6).number_format = "#,##0"
        if price is None or amount is None:
            for col in range(1, 7):
                ws.cell(row=row, column=col).fill = WARN_FILL
        row += 1

    summary = [
        ("소계", "단가가 있는 항목만 더함", quote["subtotal"]),
        ("할인", f"{quote['discount_percent']:g}%", -quote["discount"]),
        ("공급가액", "", quote["supply"]),
        ("부가세", f"{quote['vat_percent']:g}%", quote["vat"]),
        ("합계", "부가세 포함", quote["total"]),
    ]
    for label, note, value in summary:
        _line(ws, row, [label, "", note, "", "", value])
        ws.cell(row=row, column=6).number_format = "#,##0"
        if label == "합계":
            for col in range(1, 7):
                ws.cell(row=row, column=col).font = Font(bold=True)
        row += 1
    row += 1

    if quote["missing"]:
        _header(ws, row, ["확인 필요", "", "", "", "", ""])
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=6)
        row += 1
        for text in quote["missing"]:
            ws.cell(row=row, column=1, value=text).alignment = WRAP
            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=6)
            row += 1

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_report_xlsx(proposals: list[dict], bookings: list[dict], equipment_bookings: list[dict], tasks: list[dict]) -> bytes:
    """전체 보고서 엑셀: 제안, 장소 예약, 장비 예약, 할 일. 각 시트는 한 표다."""
    wb = Workbook()

    def sheet(title: str, headers: list[str], rows: list[list], widths: list[int]) -> None:
        ws = wb.create_sheet(title) if wb.worksheets and wb.active.title != "Sheet" else wb.active
        ws.title = title
        for col, w in enumerate(widths, start=1):
            ws.column_dimensions[chr(64 + col)].width = w
        _header(ws, 1, headers)
        for r, values in enumerate(rows, start=2):
            _line(ws, r, values)
        ws.freeze_panes = "A2"

    sheet("제안", ["번호", "상태", "분류", "담당자", "고객", "장소", "일정", "접수 시각", "제안 내용"],
          [[p["id"], p["status"], p["label"], p["assignee"] or "", p.get("customer") or "", p.get("venue") or "",
            p.get("schedule") or "", p["created"], p["message"]] for p in proposals],
          [8, 14, 10, 12, 18, 14, 16, 18, 60])
    sheet("장소 예약", ["장소", "날짜", "제안 번호"], [[b["venue"], b["date"], b["proposal_id"]] for b in bookings], [18, 14, 12])
    sheet("장비 예약", ["장비", "날짜", "수량", "제안 번호"], [[e["name"], e["date"], e["qty"], e["proposal_id"]] for e in equipment_bookings], [18, 14, 10, 12])
    sheet("할 일", ["할 일", "담당자", "기한", "제안 번호", "제안 내용"], [[t["text"], t["owner"] or "미배정", t["due"] or "기한 없음", t["proposal_id"], t["message"]] for t in tasks], [40, 14, 14, 12, 50])

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
