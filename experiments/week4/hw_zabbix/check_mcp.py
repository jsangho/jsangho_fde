"""LLM 없이 MCP 서버 두 개(order-mcp, zabbix-mcp)를 점검한다 (3강 check_mcp.py 방식).

도구 목록을 받아 오고, 도구를 직접 한 번씩 호출한다.

실행 (이 폴더에서):
    python check_mcp.py --fake               # 가짜 Zabbix를 띄워서 확인 (로컬)
    python check_mcp.py --eventid 12345      # 실제 Zabbix (ZABBIX_URL, ZABBIX_TOKEN 필요)
"""
import argparse
import asyncio
import os
import sys
import threading
import time
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = Path(__file__).parent


def show(result):
    text = "\n".join(c.text for c in result.content if getattr(c, "text", None))
    mark = "오류" if result.isError else "OK"
    print(f"  [{mark}] {text[:600]}{'...' if len(text) > 600 else ''}")


async def check(script: str, calls: list[tuple[str, dict]], env: dict):
    params = StdioServerParameters(command=sys.executable, args=[str(HERE / script)],
                                   cwd=str(HERE), env={**os.environ, **env})
    async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
        await s.initialize()
        tools = (await s.list_tools()).tools
        print(f"\n== {script}: 도구 {len(tools)}개")
        for t in tools:
            print(f"- {t.name}: {(t.description or '').strip().splitlines()[0]}")
        for name, args in calls:
            print(f"{name} {args}")
            show(await s.call_tool(name, args))


def start_fake_zabbix(port: int):
    import uvicorn
    sys.path.insert(0, str(HERE))
    from fake_zabbix import app
    cfg = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    threading.Thread(target=uvicorn.Server(cfg).run, daemon=True).start()
    time.sleep(1.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fake", action="store_true", help="가짜 Zabbix(127.0.0.1:18081) 사용")
    ap.add_argument("--eventid", default="1001", help="get_incident로 볼 장애 번호")
    ap.add_argument("--start", help="find_affected 시작 (기본: get_incident 예시 시각)",
                    default="2026-12-15T18:00:00+09:00")
    ap.add_argument("--end", default="2026-12-15T18:12:30+09:00")
    a = ap.parse_args()

    zenv = {}
    if a.fake:
        start_fake_zabbix(18081)
        zenv = {"ZABBIX_URL": "http://127.0.0.1:18081/api_jsonrpc.php", "ZABBIX_TOKEN": ""}

    async def run():
        await check("order_mcp.py", [
            ("find_affected", {"start": a.start, "end": a.end}),
        ], {})
        await check("zabbix_mcp.py", [
            ("get_incident", {"eventid": a.eventid}),
            ("list_problems", {"min_severity": 3}),
        ], zenv)
    asyncio.run(run())


if __name__ == "__main__":
    main()
