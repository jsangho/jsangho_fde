"""같은 질문 3개를 MCP 세 가지(범용 2개 + Afterbell)에 Claude Code(haiku)로 묻고, 도구 호출 수·시간·답을 모은다.

PC에서만 실행한다. hermes에는 아무것도 설치하지 않는다.
- 범용 MCP는 PC에서 uvx로 띄우고, SSH 터널(127.0.0.1:18081 → hermes 127.0.0.1:8081)로 Zabbix API에 붙는다.
  읽기 전용 사용자(ro_user.py)의 토큰을 쓰고, 각 MCP의 읽기 전용 설정도 켠다.
- Afterbell MCP는 서버 Agent와 같은 설정(ssh로 컨테이너 안 zabbix_mcp.py, order_mcp.py)을 쓴다.
- 토큰은 파일에서 읽어 환경변수로만 넘긴다(설정 파일·출력에 쓰지 않는다).

    python compare.py <토큰 파일> <결과 폴더>
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

TOKEN_FILE, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)

QUESTIONS = {
    "q1_open": "Zabbix에 지금 열려 있는(해결되지 않은) 장애가 있어? 있으면 번호와 이름을 알려줘.",
    "q2_window": "장애(이벤트) 173번의 실제 피해 시간대는 언제야? Zabbix 경보가 울린 시각이 아니라, 실제로 실패가 일어나기 시작해서 끝난 구간을 한국 시간(KST)으로 알려줘.",
    "q3_customers": "장애(이벤트) 173번 때문에 보상해야 할 고객은 몇 명이야? 숫자 하나로 답하고 근거를 짧게 붙여줘.",
}
SSH = ["ssh", "-o", "BatchMode=yes", "hermes", "docker", "exec", "-i", "hwzbx-order-api", "python"]
MCPS = {
    "generic3_mpeirone": {"servers": {"zbx": {
        "command": "uvx", "args": ["--from", "git+https://github.com/mpeirone/zabbix-mcp-server@0722f48ef6c3", "zabbix-mcp"],
        "env": {"ZABBIX_URL": "http://127.0.0.1:18081", "ZABBIX_TOKEN": "${ZBX_RO_TOKEN}", "READ_ONLY": "true"}}},
        "allowed": "mcp__zbx"},
    "generic_many_mhajder": {"servers": {"zbx": {
        "command": "uvx", "args": ["zabbix-mcp@0.10.0"],
        "env": {"ZABBIX_URL": "http://127.0.0.1:18081/api_jsonrpc.php", "ZABBIX_TOKEN": "${ZBX_RO_TOKEN}",
                "READ_ONLY_MODE": "true", "ZABBIX_VERIFY_SSL": "false"}}},
        "allowed": "mcp__zbx"},
    "afterbell": {"servers": {
        "zabbix": {"command": SSH[0], "args": SSH[1:] + ["zabbix_mcp.py"]},
        "order": {"command": SSH[0], "args": SSH[1:] + ["order_mcp.py"]}},
        "allowed": "mcp__zabbix,mcp__order"},
}

env = {**os.environ, "ZBX_RO_TOKEN": TOKEN_FILE.read_text().strip()}
rows = []
for name, m in MCPS.items():
    cfg = OUT / f"{name}.mcp.json"
    cfg.write_text(json.dumps({"mcpServers": m["servers"]}, indent=1))
    for qid, q in QUESTIONS.items():
        t0 = time.time()
        p = subprocess.run(["claude", "-p", q, "--model", "haiku", "--tools", "", "--mcp-config", str(cfg),
                            "--strict-mcp-config", "--allowedTools", m["allowed"], "--no-session-persistence",
                            "--max-turns", "15", "--output-format", "stream-json", "--verbose"],
                           capture_output=True, text=True, env=env, timeout=600)
        wall = time.time() - t0
        tools_listed, calls, result, meta = 0, [], "", {}
        for line in p.stdout.splitlines():
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if ev.get("type") == "system" and ev.get("subtype") == "init":
                tools_listed = len([t for t in ev.get("tools", []) if t.startswith("mcp__")])
            elif ev.get("type") == "assistant":
                calls += [c["name"] for c in ev["message"].get("content", []) if c.get("type") == "tool_use"]
            elif ev.get("type") == "result":
                result = ev.get("result", "")
                meta = {k: ev.get(k) for k in ("subtype", "num_turns", "duration_ms", "total_cost_usd", "is_error")}
        row = {"mcp": name, "q": qid, "tools_listed": tools_listed, "tool_calls": len(calls), "calls": calls,
               "wall_s": round(wall, 1), **meta, "answer": result, "rc": p.returncode}
        rows.append(row)
        (OUT / f"{name}.{qid}.stdout.jsonl").write_text(p.stdout)
        print(json.dumps({k: row[k] for k in ("mcp", "q", "tools_listed", "tool_calls", "wall_s", "subtype")}, ensure_ascii=False), flush=True)
(OUT / "results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
print("끝:", OUT / "results.json")
