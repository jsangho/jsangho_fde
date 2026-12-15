"""배포 Agent ↔ Zabbix: 배포 전 확인, 배포 중 유지보수, 배포 뒤 감시 (컨테이너 안에서 실행).

server/deploy.sh가 차례로 부른다. 판단은 zabbix_mcp.deploy_check_impl(MCP 도구 check_deploy와 같은 함수)로 한다.

    python deploy_guard.py precheck              # 열린 장애·장애 시험 중·최근 2분 실패율 → 0 통과, 1 멈춤
    python deploy_guard.py maint-start 10        # 이 호스트에 10분 유지보수(데이터는 계속 수집) → 유지보수 ID 출력
    python deploy_guard.py maint-end <ID>        # 유지보수 지우기
    python deploy_guard.py watch <since> 180     # since(Unix 초)부터 180초 감시 → 0 정상, 2 되돌리기 권고

배포 기록은 기록 폴더의 deploys.jsonl에 남는다(발표·회고용).
"""
import os
import sys
import time

import httpx

import common as C
import zabbix_mcp as Z

API = os.environ.get("ORDER_API", "http://127.0.0.1:8090")


def log(**kw) -> None:
    C.append("deploys.jsonl", {"ts": C.iso(C.now()), **kw})


def precheck(client=None, fault_mode=None) -> tuple[bool, list[str]]:
    client = client or Z.client()
    r = Z.deploy_check_impl(client, int(time.time()) - 120)
    reasons = list(r["reasons"])
    if fault_mode is None:
        try:
            fault_mode = httpx.get(f"{API}/metrics", timeout=5).json().get("fault_mode")
        except httpx.HTTPError as e:
            reasons.append(f"주문 API에 연결하지 못함: {e}")
    if fault_mode and fault_mode != "none":
        reasons.append(f"장애 시험 중(fault_mode={fault_mode}). 시험이 끝난 뒤 배포한다.")
    return not reasons, reasons


def maint_start(minutes: int, client=None) -> str:
    client = client or Z.client()
    hid = client.call("host.get", {"filter": {"host": [Z.HOST]}, "output": ["hostid"]})[0]["hostid"]
    now = int(time.time())
    res = client.call("maintenance.create", {
        "name": f"배포 {C.now().strftime('%m-%d %H:%M:%S')}", "maintenance_type": 0,  # 0: 데이터는 계속 수집
        "active_since": now - 60, "active_till": now + minutes * 60,
        "hosts": [{"hostid": hid}],
        "timeperiods": [{"timeperiod_type": 0, "start_date": now - 60, "period": minutes * 60 + 60}],
        "description": "deploy_guard.py가 만든 배포용 유지보수. 배포가 끝나면 지운다."})
    return res["maintenanceids"][0]


def maint_end(mid: str, client=None) -> None:
    (client or Z.client()).call("maintenance.delete", [mid])


def watch(since: int, seconds: int, client=None, sleep=time.sleep, health=None,
          clock=time.time) -> tuple[bool, dict]:
    """배포 뒤 seconds 동안 10초마다 주문 API 상태와 Zabbix를 본다. 나빠지면 바로 멈춘다."""
    client = client or Z.client()
    health = health or (lambda: httpx.get(f"{API}/health", timeout=5).status_code == 200)
    bad_health, end, rounds = 0, clock() + seconds, 0
    while True:
        rounds += 1
        try:
            ok_h = health()
        except httpx.HTTPError:
            ok_h = False
        bad_health = 0 if ok_h else bad_health + 1
        r = Z.deploy_check_impl(client, since, int(clock()))
        if bad_health >= 3:
            r["reasons"].append("주문 API가 30초 넘게 응답하지 않음")
        if r["reasons"] or clock() >= end or rounds > seconds // Z.POLL_SEC + 1:
            return not r["reasons"], r
        sleep(Z.POLL_SEC)


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else ""
    if cmd == "precheck":
        ok, reasons = precheck()
        log(step="precheck", ok=ok, reasons=reasons)
        print("배포 전 확인: 통과" if ok else "배포 전 확인: 멈춤\n- " + "\n- ".join(reasons))
        return 0 if ok else 1
    if cmd == "maint-start":
        mid = maint_start(int(argv[1]) if len(argv) > 1 else 10)
        log(step="maint-start", maintenanceid=mid)
        print(mid)
        return 0
    if cmd == "maint-end":
        maint_end(argv[1])
        log(step="maint-end", maintenanceid=argv[1])
        print("유지보수를 지웠다:", argv[1])
        return 0
    if cmd == "watch":
        since, secs = int(argv[1]), int(argv[2]) if len(argv) > 2 else 180
        ok, r = watch(since, secs)
        log(step="watch", ok=ok, reasons=r["reasons"], since=r["since"], until=r["until"])
        rates = ", ".join(f"{v['label']} {v['max']:.0%}" if v["max"] is not None else f"{v['label']} 기록 없음"
                          for v in r["max_rates"].values())
        print(f"배포 뒤 감시 {r['since']} ~ {r['until']}: 최대 실패율 {rates}")
        print("판정: 정상" if ok else "판정: 되돌리기 권고\n- " + "\n- ".join(r["reasons"]))
        return 0 if ok else 2
    print(__doc__)
    return 64


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
