"""공통: 기록 파일 위치, JSON Lines 읽기·쓰기, 시각.

기록 형식은 3강 설계서 "가상 데이터·로그 형식" 표를 따른다.
- orders.jsonl: order_id, customer_id, store_id, rider_id, created_at, amount, status
- order_events.jsonl: order_id, ts, event(접수, 조리 시작, 배차 지연, 픽업, 배달 완료, 취소), actor, reason
- payments.jsonl: payment_id, order_id, ts, result(성공, 실패), amount
"""
import json
import os
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

KST = timezone(timedelta(hours=9))
EVENTS = ("접수", "조리 시작", "배차 지연", "픽업", "배달 완료", "취소")
_lock = threading.Lock()


def data_dir() -> Path:
    """기록 폴더. 호출할 때마다 환경변수를 읽어 테스트가 바꿀 수 있게 한다."""
    d = Path(os.environ.get("ORDER_DATA_DIR", Path(__file__).parent / "data"))
    d.mkdir(parents=True, exist_ok=True)
    return d


def now() -> datetime:
    return datetime.now(KST)


def iso(t: datetime) -> str:
    return t.astimezone(KST).isoformat(timespec="seconds")


def parse(ts: str) -> datetime:
    t = datetime.fromisoformat(ts)
    return t if t.tzinfo else t.replace(tzinfo=KST)


def append(name: str, row: dict) -> None:
    with _lock, open(data_dir() / name, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def read(name: str, since: str | None = None, field: str = "ts", until: str | None = None,
         contains: str | None = None) -> list[dict]:
    """JSON Lines를 읽는다. since(ISO 시각)를 주면 field가 그보다 이른 줄, until을 주면 그보다 늦은 줄은
    풀지 않고 건너뛴다. contains를 주면 그 글자가 없는 줄도 건너뛴다(주문 번호로 찾을 때).

    시각은 모두 iso()로 쓴 같은 형식(+09:00)이라 글자 비교로 앞뒤를 가릴 수 있다.
    기록이 쌓여도 장애 시간대 근처만 풀어서 빠르고 메모리를 적게 쓴다(2026-12-18: 주문 16만 건에서
    전체를 풀다가 160MB 컨테이너가 메모리 부족으로 죽었다).
    """
    p = data_dir() / name
    if not p.exists():
        return []
    key = f'"{field}": "'
    out = []
    with open(p, encoding="utf-8") as f:
        for line in f:
            if not line.strip() or (contains and contains not in line):
                continue
            if since or until:
                i = line.find(key)
                v = line[i + len(key):i + len(key) + 25] if i >= 0 else None
                if v is not None and ((since and v < since) or (until and v > until)):
                    continue
            out.append(json.loads(line))
    return out
