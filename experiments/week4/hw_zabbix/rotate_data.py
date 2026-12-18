"""오래된 주문·결제·이벤트 기록을 압축 보관으로 옮긴다 (컨테이너 안에서 실행, 2026-12-18).

부하 생성기가 하루 약 5만 건씩 쌓아 기록이 계속 커진다(12-18에 주문 16만 건, 28MB). 조회는 장애 시간대만 읽도록
고쳤지만(메모리 수정), 파일은 계속 커지므로 오래된 줄을 archive/로 옮긴다.

남기는 줄
- days일 안의 기록
- 저장된 장애 결과(plan_cache)의 실제 피해 시간 앞 2시간 ~ 뒤 2시간 (시연 장애 173·174·177 포함, 조사·연락 Agent가 다시 읽는다)
- 아직 끝나지 않은 주문(배달 완료·취소 전)의 모든 줄
옮긴 줄은 archive/<파일>-<날짜>.jsonl.gz에 붙여 쓰고, 옮긴 줄의 가장 큰 번호를 id_floor에 남긴다(번호를 다시 쓰지 않게).

    docker exec hwzbx-order-api python rotate_data.py              # 옮길 줄 수만 보여 준다
    docker exec hwzbx-order-api python rotate_data.py --yes        # 실제로 옮긴다(부하 생성기를 멈춘 뒤: server/rotate.sh)
    docker exec hwzbx-order-api python rotate_data.py --days 3 --yes
"""
import gzip
import json
import os
import re
import sys
from datetime import timedelta

import common as C

FILES = {"orders.jsonl": "created_at", "order_events.jsonl": "ts", "payments.jsonl": "ts"}
DONE = ("배달 완료", "취소")
MARGIN = timedelta(hours=2)
_OID = re.compile(r'"order_id": "([^"]+)"')
_NUM = re.compile(r'"(?:order|payment)_id": "[OP]-(\d+)"')


def keep_windows() -> list[tuple[str, str]]:
    """저장된 장애 결과의 실제 피해 시간 ± 2시간 (ISO 글자, 비교용)."""
    out = []
    d = C.data_dir() / "plan_cache"
    for f in (sorted(d.glob("*.json")) if d.exists() else []):
        try:
            w = json.loads(f.read_text(encoding="utf-8"))["window"]
            out.append((C.iso(C.parse(w["start"]) - MARGIN), C.iso(C.parse(w["end"]) + MARGIN)))
        except (KeyError, ValueError):
            continue
    return out


def _field(line: str, key: str) -> str | None:
    k = f'"{key}": "'
    i = line.find(k)
    return line[i + len(k):i + len(k) + 25] if i >= 0 else None


def open_orders() -> set:
    """아직 끝나지 않은 주문(마지막 상태가 배달 완료·취소가 아님)."""
    last = {}
    f = C.data_dir() / "orders.jsonl"
    if f.exists():
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                m = _OID.search(line)
                if m:
                    last[m.group(1)] = (_field(line, "status") or "")[:5]
    return {k for k, s in last.items() if not s.startswith(DONE)}


def plan(days: float) -> dict:
    """파일마다 (남길 줄 수, 옮길 줄 수). 실제로 옮기지 않는다."""
    return run(days, yes=False)


def run(days: float, yes: bool) -> dict:
    d = C.data_dir()
    cutoff = C.iso(C.now() - timedelta(days=days))
    wins, active = keep_windows(), open_orders()
    stamp = C.now().strftime("%Y%m%d-%H%M%S")
    hi, result = 0, {}
    for name, key in FILES.items():
        f = d / name
        if not f.exists():
            continue
        kept = moved = 0
        tmp = f.with_suffix(".rotate.tmp")
        arc = None
        out = open(tmp, "w", encoding="utf-8") if yes else None
        try:
            with open(f, encoding="utf-8") as fh:
                for line in fh:
                    if not line.strip():
                        continue
                    v = _field(line, key)
                    m = _OID.search(line)
                    keep = (v is None or v >= cutoff or any(a <= v <= b for a, b in wins)
                            or (m is not None and m.group(1) in active))
                    if keep:
                        kept += 1
                        if out:
                            out.write(line)
                        continue
                    moved += 1
                    for n in _NUM.finditer(line):
                        hi = max(hi, int(n.group(1)))
                    if yes:
                        if arc is None:
                            (d / "archive").mkdir(exist_ok=True)
                            arc = gzip.open(d / "archive" / f"{f.stem}-{stamp}.jsonl.gz", "at", encoding="utf-8")
                        arc.write(line)
        finally:
            if out:
                out.close()
            if arc:
                arc.close()
        if yes:
            if moved:
                os.replace(tmp, f)  # 새 파일로 바꾼다(주문 API의 진행 중 주문 색인은 파일이 바뀐 것을 보고 다시 읽는다)
            else:
                tmp.unlink()
        result[name] = {"kept": kept, "moved": moved}
    if yes and hi:
        floor = d / "id_floor"
        old = int(floor.read_text().strip() or 0) if floor.exists() else 0
        floor.write_text(str(max(old, hi)))
    result["_"] = {"cutoff": cutoff, "windows": len(wins), "open_orders": len(active), "max_moved_id": hi}
    return result


def main(argv: list[str]) -> None:
    days = float(argv[argv.index("--days") + 1]) if "--days" in argv else 2
    yes = "--yes" in argv
    r = run(days, yes)
    info = r.pop("_")
    print(f"기준: {info['cutoff']} 이전, 보존 구간 {info['windows']}개(저장된 장애 ±2시간), 진행 중 주문 {info['open_orders']}건")
    for name, x in r.items():
        print(f"- {name}: 남김 {x['kept']:,}줄, {'옮김' if yes else '옮길 줄'} {x['moved']:,}줄")
    if not yes:
        print("(실제로 옮기려면 --yes. 부하 생성기를 멈춘 뒤에: server/rotate.sh)")


if __name__ == "__main__":
    main(sys.argv[1:])
