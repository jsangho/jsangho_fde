#!/usr/bin/env bash
# 총괄 Agent (허브형): Claude Code haiku가 MCP 도구 list_agents, ask_agent만 써서
# 하위 에이전트(장애 조사 9002, 보상 9003, 배포 9004)에게 A2A로 일을 나눠 맡기고 한 장으로 보고한다.
# 읽기와 제안만 한다. 지급과 배포는 사람이 한다.
# 사용: ./ask_lead.sh "12시 35분쯤 겹친 장애들 정리해줘. 보상은 어떻게 하고, 지금 배포해도 돼?"
# 먼저 하위 에이전트를 띄운다: ~/hw_zabbix/a2a/start.sh
set -uo pipefail
cd "$(dirname "$0")"
A2A="$(cd ../a2a && pwd)"
TRACE="$(mktemp /tmp/lead_trace.XXXXXX)"
trap 'rm -f "$TRACE"' EXIT
MCP=$(printf '{"mcpServers":{"lead":{"command":"%s","args":["%s"],"env":{"LEAD_TRACE":"%s"}}}}' \
  "$A2A/.venv/bin/python" "$A2A/lead_mcp.py" "$TRACE")
START=$(date +%s)
MCP_TOOL_TIMEOUT=200000 ~/.local/bin/claude -p "$1" \
  --model haiku \
  --tools "" \
  --append-system-prompt "$(cat lead_prompt.md)" \
  --mcp-config "$MCP" --strict-mcp-config \
  --allowedTools "mcp__lead__list_agents,mcp__lead__ask_agent" \
  --no-session-persistence \
  --max-turns 10
RC=$?
echo
echo "---- 총괄 Agent가 맡긴 일 (A2A, $(( $(date +%s) - START ))초) ----"
"$A2A/.venv/bin/python" - "$TRACE" <<'PY'
import json, sys
for i, line in enumerate(open(sys.argv[1], encoding="utf-8"), 1):
    t = json.loads(line)
    first = (t["answer"].strip().splitlines() or [""])[0][:70]
    print(f"{i}. → {t['agent']} ({t['sec']}초{'' if t['ok'] else ', 실패'}): {t['message'][:60]}")
    print(f"     ← {first}")
PY
exit $RC
