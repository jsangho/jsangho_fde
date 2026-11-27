"""행사 제안 저장소 (SQLite, 로컬 전용).

- proposals: 제안 한 건. 제안 원문, 판정 결과(JSON), 상태, 담당자를 가진다.
- proposal_events: 제안마다 이력. 접수, 상태 변경, 담당자 변경, 메모를 시간순으로 남긴다.
- 모든 조회와 변경은 user_id로 막는다. 다른 사용자의 제안은 보이지 않는다.
"""

import json
import sqlite3
import time
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[5] / "data" / "proposals.db"  # backend/data
STATUSES = ["접수", "검토 중", "조건 확인 완료", "확정", "보류", "반려"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS proposals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    message TEXT NOT NULL,
    label TEXT,
    status TEXT NOT NULL,
    assignee TEXT NOT NULL DEFAULT '',
    result_json TEXT NOT NULL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    venue TEXT NOT NULL,
    date TEXT NOT NULL,
    proposal_id INTEGER NOT NULL REFERENCES proposals(id),
    created_at REAL NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_bookings_venue_date ON bookings(user_id, venue, date);
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    name TEXT NOT NULL,
    contact TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    UNIQUE (user_id, name)
);
CREATE TABLE IF NOT EXISTS staff (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT '',
    UNIQUE (user_id, name)
);
CREATE TABLE IF NOT EXISTS checklist_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    proposal_id INTEGER NOT NULL REFERENCES proposals(id),
    text TEXT NOT NULL,
    owner TEXT NOT NULL DEFAULT '',
    due TEXT NOT NULL DEFAULT '',
    done INTEGER NOT NULL DEFAULT 0,
    sort INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS equipment_bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    equipment TEXT NOT NULL,
    date TEXT NOT NULL,
    qty INTEGER NOT NULL,
    proposal_id INTEGER NOT NULL REFERENCES proposals(id)
);
CREATE INDEX IF NOT EXISTS ix_equipment_bookings ON equipment_bookings(user_id, equipment, date);
CREATE TABLE IF NOT EXISTS proposal_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    proposal_id INTEGER NOT NULL REFERENCES proposals(id),
    kind TEXT NOT NULL,
    detail TEXT NOT NULL,
    at REAL NOT NULL
);
"""


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _connect() as conn:
        conn.executescript(SCHEMA)
        # 이전 버전 DB에는 할인율 칸이 없으므로 한 번 추가한다.
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(proposals)").fetchall()]
        if "discount_percent" not in cols:
            conn.execute("ALTER TABLE proposals ADD COLUMN discount_percent REAL NOT NULL DEFAULT 0")
        if "customer_id" not in cols:
            conn.execute("ALTER TABLE proposals ADD COLUMN customer_id INTEGER")
        # 손님이 낸 제안의 주인(손님 계정의 주최사 ID). 운영자가 낸 제안은 비어 있다.
        if "owner_customer_id" not in cols:
            conn.execute("ALTER TABLE proposals ADD COLUMN owner_customer_id TEXT")


def _event(conn, proposal_id: int, kind: str, detail: str) -> None:
    conn.execute(
        "INSERT INTO proposal_events (proposal_id, kind, detail, at) VALUES (?, ?, ?, ?)",
        (proposal_id, kind, detail, time.time()),
    )


def create(user_id: str, message: str, result: dict, owner_customer_id: str | None = None) -> int:
    """채팅으로 보낸 제안을 저장한다. 처음 상태는 '접수'다.
    user_id는 자원을 검사한 데이터 주인(운영자 자원 풀)이고, owner_customer_id는 낸 손님의 주최사 ID다."""
    now = time.time()
    payload = {k: v for k, v in result.items() if k != "session"}
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO proposals (user_id, message, label, status, result_json, created_at, updated_at, owner_customer_id)"
            " VALUES (?, ?, ?, '접수', ?, ?, ?, ?)",
            (user_id, message, result.get("label"), json.dumps(payload, ensure_ascii=False), now, now, owner_customer_id),
        )
        pid = cur.lastrowid
        _event(conn, pid, "접수", f"제안 접수 · 분류 {result.get('label') or '빈값'}")
    return pid


def _row_to_dict(row) -> dict:
    return {
        "id": row["id"],
        "owner_customer_id": row["owner_customer_id"] if "owner_customer_id" in row.keys() else None,
        "message": row["message"],
        "label": row["label"],
        "status": row["status"],
        "assignee": row["assignee"],
        "customer_id": row["customer_id"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def list_for_user(user_id: str, status: str | None = None, q: str | None = None) -> list[dict]:
    sql = "SELECT * FROM proposals WHERE user_id = ?"
    args: list = [user_id]
    if status:
        sql += " AND status = ?"
        args.append(status)
    if q:
        sql += " AND message LIKE ?"
        args.append(f"%{q}%")
    sql += " ORDER BY updated_at DESC"
    with _connect() as conn:
        return [_row_to_dict(r) for r in conn.execute(sql, args).fetchall()]


def get_for_user(user_id: str, proposal_id: int) -> dict | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM proposals WHERE id = ? AND user_id = ?", (proposal_id, user_id)).fetchone()
        if row is None:
            return None
        events = conn.execute(
            "SELECT kind, detail, at FROM proposal_events WHERE proposal_id = ? ORDER BY id", (proposal_id,)
        ).fetchall()
    return {
        **_row_to_dict(row),
        "discount_percent": row["discount_percent"],
        "customer_id": row["customer_id"],
        "result": json.loads(row["result_json"]),
        "history": [{"kind": e["kind"], "detail": e["detail"], "at": e["at"]} for e in events],
    }


# ---------- 손님 쪽 조회 (주최사 기준) ----------

def list_for_customer(customer_id: str) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, message, label, status, created_at, updated_at FROM proposals"
            " WHERE owner_customer_id = ? ORDER BY created_at DESC",
            (customer_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_for_customer(customer_id: str, proposal_id: int) -> dict | None:
    """주최사 소유 제안 한 건. 다른 주최사의 제안이면 None이다(존재 여부를 알리지 않는다)."""
    with _connect() as conn:
        row = conn.execute(
            "SELECT user_id FROM proposals WHERE id = ? AND owner_customer_id = ?", (proposal_id, customer_id)
        ).fetchone()
    if row is None:
        return None
    return get_for_user(row["user_id"], proposal_id)


def cancel_for_customer(customer_id: str, proposal_id: int) -> str:
    """손님이 낸 제안을 취소한다. 접수 상태일 때만 된다. 반환: ok | not_found | not_cancelable"""
    with _connect() as conn:
        row = conn.execute(
            "SELECT user_id, status FROM proposals WHERE id = ? AND owner_customer_id = ?", (proposal_id, customer_id)
        ).fetchone()
    if row is None:
        return "not_found"
    if row["status"] != "접수":
        return "not_cancelable"
    delete_for_user(row["user_id"], proposal_id)
    return "ok"


def detach_owner(customer_id: str) -> int:
    """계정을 지울 때 제안 기록은 남기고 주최사 연결만 끊는다. 끊긴 제안은 손님 화면에 나오지 않는다."""
    with _connect() as conn:
        cur = conn.execute(
            "UPDATE proposals SET owner_customer_id = 'withdrawn' WHERE owner_customer_id = ?", (customer_id,))
        return cur.rowcount


def last_activity(customer_id: str) -> float | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT MAX(updated_at) AS t FROM proposals WHERE owner_customer_id = ?", (customer_id,)).fetchone()
    return row["t"] if row and row["t"] else None


def _owned(conn, user_id: str, proposal_id: int) -> bool:
    return conn.execute("SELECT 1 FROM proposals WHERE id = ? AND user_id = ?", (proposal_id, user_id)).fetchone() is not None


def set_status(user_id: str, proposal_id: int, status: str) -> bool:
    if status not in STATUSES:
        raise ValueError("허용되지 않은 상태입니다.")
    with _connect() as conn:
        if not _owned(conn, user_id, proposal_id):
            return False
        cur = conn.execute("SELECT status FROM proposals WHERE id = ?", (proposal_id,)).fetchone()
        if cur["status"] == status:
            return True
        conn.execute("UPDATE proposals SET status = ?, updated_at = ? WHERE id = ?", (status, time.time(), proposal_id))
        _event(conn, proposal_id, "상태", f"{cur['status']} → {status}")
    return True


def set_assignee(user_id: str, proposal_id: int, assignee: str) -> bool:
    assignee = assignee.strip()[:40]
    with _connect() as conn:
        if not _owned(conn, user_id, proposal_id):
            return False
        conn.execute("UPDATE proposals SET assignee = ?, updated_at = ? WHERE id = ?", (assignee, time.time(), proposal_id))
        _event(conn, proposal_id, "담당", f"담당자: {assignee or '없음'}")
    return True


def add_note(user_id: str, proposal_id: int, text: str, to_customer: bool = False) -> bool:
    """운영 메모를 남긴다. to_customer면 손님에게도 보이는 안내로 남긴다(예: 반려 사유)."""
    text = text.strip()[:1000]
    if not text:
        raise ValueError("메모 내용을 입력해 주세요.")
    with _connect() as conn:
        if not _owned(conn, user_id, proposal_id):
            return False
        conn.execute("UPDATE proposals SET updated_at = ? WHERE id = ?", (time.time(), proposal_id))
        _event(conn, proposal_id, "손님 안내" if to_customer else "메모", text)
    return True


def customer_notices(proposal_id: int) -> list[dict]:
    """손님에게 보이는 운영 안내만 골라 준다. 내부 메모는 나가지 않는다."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT detail, at FROM proposal_events WHERE proposal_id = ? AND kind = '손님 안내' ORDER BY id",
            (proposal_id,),
        ).fetchall()
    return [{"text": r["detail"], "at": r["at"]} for r in rows]


def delete_for_user(user_id: str, proposal_id: int) -> bool:
    """제안과 그 이력을 지운다. 되돌릴 수 없다. 다른 사용자의 제안은 지우지 않는다."""
    with _connect() as conn:
        if not _owned(conn, user_id, proposal_id):
            return False
        conn.execute("DELETE FROM bookings WHERE proposal_id = ?", (proposal_id,))
        conn.execute("DELETE FROM equipment_bookings WHERE proposal_id = ?", (proposal_id,))
        conn.execute("DELETE FROM checklist_items WHERE proposal_id = ?", (proposal_id,))
        conn.execute("DELETE FROM proposal_events WHERE proposal_id = ?", (proposal_id,))
        conn.execute("DELETE FROM proposals WHERE id = ?", (proposal_id,))
    return True


# ---------- 예약 장부 ----------
# 확정된 제안만 장소와 날짜를 예약한다. 같은 사용자의 같은 장소, 같은 날짜에는 한 건만 들어간다.

def booking_for(user_id: str, venue: str, date: str) -> int | None:
    """그 장소와 날짜를 잡고 있는 제안 번호. 없으면 None."""
    with _connect() as conn:
        row = conn.execute(
            "SELECT proposal_id FROM bookings WHERE user_id = ? AND venue = ? AND date = ?", (user_id, venue, date)
        ).fetchone()
    return row["proposal_id"] if row else None


def book(user_id: str, proposal_id: int, venue: str, date: str) -> None:
    with _connect() as conn:
        holder = conn.execute(
            "SELECT proposal_id FROM bookings WHERE user_id = ? AND venue = ? AND date = ?", (user_id, venue, date)
        ).fetchone()
        if holder is not None:
            if holder["proposal_id"] == proposal_id:
                return
            raise ValueError(f"{venue} {date}에는 이미 제안 {holder['proposal_id']}이(가) 확정되어 있습니다.")
        conn.execute(
            "INSERT INTO bookings (user_id, venue, date, proposal_id, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, venue, date, proposal_id, time.time()),
        )
        _event(conn, proposal_id, "예약", f"{venue} {date} 예약 기록")


def unbook(user_id: str, proposal_id: int) -> None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT venue, date FROM bookings WHERE user_id = ? AND proposal_id = ?", (user_id, proposal_id)
        ).fetchone()
        if row is None:
            return
        conn.execute("DELETE FROM bookings WHERE user_id = ? AND proposal_id = ?", (user_id, proposal_id))
        _event(conn, proposal_id, "예약 해제", f"{row['venue']} {row['date']} 예약 해제")


def list_bookings(user_id: str) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT venue, date, proposal_id FROM bookings WHERE user_id = ? ORDER BY date, venue", (user_id,)
        ).fetchall()
    return [{"venue": r["venue"], "date": r["date"], "proposal_id": r["proposal_id"]} for r in rows]


# ---------- 장비 예약 ----------
# 확정된 제안이 날짜별로 잡은 장비 수량. 날짜별 남은 수량 = 사용 가능 재고 - 다른 확정 제안이 잡은 수량.

def equipment_reserved(user_id: str, equipment: str, date: str, exclude_proposal: int | None = None) -> int:
    sql = "SELECT COALESCE(SUM(qty), 0) AS total FROM equipment_bookings WHERE user_id = ? AND equipment = ? AND date = ?"
    args: list = [user_id, equipment, date]
    if exclude_proposal is not None:
        sql += " AND proposal_id != ?"
        args.append(exclude_proposal)
    with _connect() as conn:
        return int(conn.execute(sql, args).fetchone()["total"])


def set_equipment(user_id: str, proposal_id: int, requests: list[tuple[str, str, int]]) -> None:
    """이 제안의 장비 예약을 다시 쓴다. requests는 (장비 이름, 날짜, 수량) 목록."""
    with _connect() as conn:
        conn.execute("DELETE FROM equipment_bookings WHERE user_id = ? AND proposal_id = ?", (user_id, proposal_id))
        for name, date, qty in requests:
            conn.execute(
                "INSERT INTO equipment_bookings (user_id, equipment, date, qty, proposal_id) VALUES (?, ?, ?, ?, ?)",
                (user_id, name, date, qty, proposal_id),
            )
        if requests:
            text = ", ".join(f"{n} {q}개" for n, _, q in requests)
            _event(conn, proposal_id, "장비 예약", text)


def release_equipment(user_id: str, proposal_id: int) -> None:
    with _connect() as conn:
        n = conn.execute("SELECT COUNT(*) AS c FROM equipment_bookings WHERE user_id = ? AND proposal_id = ?", (user_id, proposal_id)).fetchone()["c"]
        if not n:
            return
        conn.execute("DELETE FROM equipment_bookings WHERE user_id = ? AND proposal_id = ?", (user_id, proposal_id))
        _event(conn, proposal_id, "장비 예약 해제", f"장비 {n}건 예약 해제")


def list_equipment_bookings(user_id: str) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT equipment, date, qty, proposal_id FROM equipment_bookings WHERE user_id = ? ORDER BY date, equipment",
            (user_id,),
        ).fetchall()
    return [{"name": r["equipment"], "date": r["date"], "qty": r["qty"], "proposal_id": r["proposal_id"]} for r in rows]


def set_discount(user_id: str, proposal_id: int, percent: float) -> bool:
    """견적 할인율(%). 0 이상 100 이하다."""
    if not 0 <= percent <= 100:
        raise ValueError("할인율은 0에서 100 사이여야 합니다.")
    with _connect() as conn:
        if not _owned(conn, user_id, proposal_id):
            return False
        old = conn.execute("SELECT discount_percent FROM proposals WHERE id = ?", (proposal_id,)).fetchone()["discount_percent"]
        if float(old) == float(percent):
            return True
        conn.execute("UPDATE proposals SET discount_percent = ?, updated_at = ? WHERE id = ?", (percent, time.time(), proposal_id))
        _event(conn, proposal_id, "할인", f"할인율 {old:g}% → {percent:g}%")
    return True


def add_event(user_id: str, proposal_id: int, kind: str, detail: str) -> bool:
    with _connect() as conn:
        if not _owned(conn, user_id, proposal_id):
            return False
        _event(conn, proposal_id, kind, detail)
    return True


# ---------- 고객 (주최사) ----------

def _customer_row(r) -> dict:
    return {"id": r["id"], "name": r["name"], "contact": r["contact"], "email": r["email"], "note": r["note"]}


def list_customers(user_id: str) -> list[dict]:
    """고객 목록과 연결된 제안 수, 확정 수, 가장 최근 제안 시각."""
    with _connect() as conn:
        rows = conn.execute(
            """SELECT c.*,
                      COUNT(p.id) AS proposal_count,
                      SUM(CASE WHEN p.status = '확정' THEN 1 ELSE 0 END) AS confirmed_count,
                      MAX(p.updated_at) AS last_at
               FROM customers c LEFT JOIN proposals p ON p.customer_id = c.id AND p.user_id = c.user_id
               WHERE c.user_id = ? GROUP BY c.id ORDER BY c.name""",
            (user_id,),
        ).fetchall()
    return [{**_customer_row(r), "proposal_count": r["proposal_count"], "confirmed_count": r["confirmed_count"] or 0, "last_at": r["last_at"]} for r in rows]


def get_customer(user_id: str, customer_id: int) -> dict | None:
    with _connect() as conn:
        r = conn.execute("SELECT * FROM customers WHERE id = ? AND user_id = ?", (customer_id, user_id)).fetchone()
        if r is None:
            return None
        proposals = conn.execute(
            "SELECT id, message, status, label, updated_at FROM proposals WHERE customer_id = ? AND user_id = ? ORDER BY updated_at DESC",
            (customer_id, user_id),
        ).fetchall()
    return {
        **_customer_row(r),
        "proposals": [{"id": p["id"], "message": p["message"][:80], "status": p["status"], "label": p["label"], "updated_at": p["updated_at"]} for p in proposals],
    }


def create_customer(user_id: str, name: str, contact: str, email: str, note: str) -> int:
    name = name.strip()
    if not name:
        raise ValueError("고객 이름을 입력해 주세요.")
    try:
        with _connect() as conn:
            cur = conn.execute(
                "INSERT INTO customers (user_id, name, contact, email, note, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, name, contact.strip(), email.strip(), note.strip(), time.time()),
            )
            return cur.lastrowid
    except sqlite3.IntegrityError:
        raise ValueError("같은 이름의 고객이 이미 있습니다.")


def update_customer(user_id: str, customer_id: int, name: str, contact: str, email: str, note: str) -> bool:
    name = name.strip()
    if not name:
        raise ValueError("고객 이름을 입력해 주세요.")
    try:
        with _connect() as conn:
            cur = conn.execute(
                "UPDATE customers SET name = ?, contact = ?, email = ?, note = ? WHERE id = ? AND user_id = ?",
                (name, contact.strip(), email.strip(), note.strip(), customer_id, user_id),
            )
            return cur.rowcount > 0
    except sqlite3.IntegrityError:
        raise ValueError("같은 이름의 고객이 이미 있습니다.")


def set_proposal_customer(user_id: str, proposal_id: int, customer_id: int | None) -> bool:
    with _connect() as conn:
        if not _owned(conn, user_id, proposal_id):
            return False
        if customer_id is not None:
            if conn.execute("SELECT 1 FROM customers WHERE id = ? AND user_id = ?", (customer_id, user_id)).fetchone() is None:
                raise ValueError("고객을 찾을 수 없습니다.")
        conn.execute("UPDATE proposals SET customer_id = ?, updated_at = ? WHERE id = ?", (customer_id, time.time(), proposal_id))
        _event(conn, proposal_id, "고객", "고객 연결 해제" if customer_id is None else f"고객 연결 (고객 {customer_id})")
    return True


# ---------- 담당자 명단 ----------

def list_staff(user_id: str) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute("SELECT id, name, role FROM staff WHERE user_id = ? ORDER BY name", (user_id,)).fetchall()
    return [{"id": r["id"], "name": r["name"], "role": r["role"]} for r in rows]


def add_staff(user_id: str, name: str, role: str) -> None:
    name = name.strip()
    if not name:
        raise ValueError("담당자 이름을 입력해 주세요.")
    try:
        with _connect() as conn:
            conn.execute("INSERT INTO staff (user_id, name, role) VALUES (?, ?, ?)", (user_id, name, role.strip()))
    except sqlite3.IntegrityError:
        raise ValueError("같은 이름의 담당자가 이미 있습니다.")


def delete_staff(user_id: str, staff_id: int) -> bool:
    """담당자 명단에서만 뺀다. 이미 배정된 할 일의 담당자 이름은 그대로 둔다."""
    with _connect() as conn:
        cur = conn.execute("DELETE FROM staff WHERE id = ? AND user_id = ?", (staff_id, user_id))
        return cur.rowcount > 0


# ---------- 현장 체크리스트 ----------

DEFAULT_CHECKLIST = [
    "장소 예약이 예약 장부와 맞는지 확인",
    "장비 수량을 계약 장비 목록과 대조해 준비",
    "장비 점검과 전원, 케이블 확인",
    "현장 동선과 안내 위치 배치",
    "참가자 명단과 안내 준비",
    "행사 종료 후 장비 반납과 정산",
]


def checklist_for(user_id: str, proposal_id: int) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, text, owner, due, done FROM checklist_items WHERE user_id = ? AND proposal_id = ? ORDER BY sort, id",
            (user_id, proposal_id),
        ).fetchall()
    return [{"id": r["id"], "text": r["text"], "owner": r["owner"], "due": r["due"], "done": bool(r["done"])} for r in rows]


def ensure_default_checklist(user_id: str, proposal_id: int, due: str) -> None:
    """확정된 제안에 기본 체크리스트를 한 번만 넣는다. 기한은 행사 날짜다."""
    with _connect() as conn:
        n = conn.execute("SELECT COUNT(*) AS c FROM checklist_items WHERE proposal_id = ?", (proposal_id,)).fetchone()["c"]
        if n:
            return
        for i, text in enumerate(DEFAULT_CHECKLIST):
            conn.execute(
                "INSERT INTO checklist_items (user_id, proposal_id, text, owner, due, done, sort) VALUES (?, ?, ?, '', ?, 0, ?)",
                (user_id, proposal_id, text, due, i),
            )


def add_checklist_item(user_id: str, proposal_id: int, text: str, owner: str, due: str) -> int:
    text = text.strip()
    if not text:
        raise ValueError("할 일 내용을 입력해 주세요.")
    with _connect() as conn:
        if not _owned(conn, user_id, proposal_id):
            raise LookupError("제안을 찾을 수 없습니다.")
        sort = conn.execute("SELECT COALESCE(MAX(sort), 0) + 1 AS n FROM checklist_items WHERE proposal_id = ?", (proposal_id,)).fetchone()["n"]
        cur = conn.execute(
            "INSERT INTO checklist_items (user_id, proposal_id, text, owner, due, done, sort) VALUES (?, ?, ?, ?, ?, 0, ?)",
            (user_id, proposal_id, text[:200], owner.strip()[:40], due, sort),
        )
        return cur.lastrowid


def update_checklist_item(user_id: str, item_id: int, done: bool | None, owner: str | None, due: str | None) -> bool:
    with _connect() as conn:
        row = conn.execute("SELECT proposal_id, done FROM checklist_items WHERE id = ? AND user_id = ?", (item_id, user_id)).fetchone()
        if row is None:
            return False
        if done is not None:
            conn.execute("UPDATE checklist_items SET done = ? WHERE id = ?", (1 if done else 0, item_id))
        if owner is not None:
            conn.execute("UPDATE checklist_items SET owner = ? WHERE id = ?", (owner.strip()[:40], item_id))
        if due is not None:
            conn.execute("UPDATE checklist_items SET due = ? WHERE id = ?", (due, item_id))
        return True


def delete_checklist_item(user_id: str, item_id: int) -> bool:
    with _connect() as conn:
        cur = conn.execute("DELETE FROM checklist_items WHERE id = ? AND user_id = ?", (item_id, user_id))
        return cur.rowcount > 0


def open_tasks(user_id: str) -> list[dict]:
    """확정된 제안들의 아직 끝나지 않은 할 일. 기한이 빠른 순서로 보여 준다."""
    with _connect() as conn:
        rows = conn.execute(
            """SELECT c.id, c.text, c.owner, c.due, c.proposal_id, p.message
               FROM checklist_items c JOIN proposals p ON p.id = c.proposal_id
               WHERE c.user_id = ? AND c.done = 0 AND p.status = '확정'
               ORDER BY (c.due = ''), c.due, c.id""",
            (user_id,),
        ).fetchall()
    return [{"id": r["id"], "text": r["text"], "owner": r["owner"], "due": r["due"], "proposal_id": r["proposal_id"], "message": r["message"][:60]} for r in rows]


def reset_all() -> None:
    """모든 제안, 예약, 고객, 할 일, 담당자 기록을 지운다. 표는 남긴다."""
    with _connect() as conn:
        for table in ["checklist_items", "equipment_bookings", "bookings", "proposal_events", "proposals", "customers", "staff"]:
            conn.execute(f"DELETE FROM {table}")
