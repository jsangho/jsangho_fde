#!/usr/bin/env bash
# 서버 안의 Agent(Claude Code, 구독 로그인)가 MCP 도구만으로 조회한다.
# 내장 도구(Bash, 파일 읽기·쓰기, 웹)는 --tools "" 로 모두 끈다. MCP 서버는 mcp.json 것만 쓴다.
# 사용: ./ask.sh "질문"
cd "$(dirname "$0")"
exec ~/.local/bin/claude -p "$1" \
  --model haiku \
  --tools "" \
  --mcp-config mcp.json --strict-mcp-config \
  --allowedTools "mcp__order__get_order,mcp__order__get_events,mcp__order__find_affected,mcp__zabbix__get_incident,mcp__zabbix__list_problems,mcp__zabbix__get_outage_window,mcp__zabbix__get_fail_rate_history,mcp__zabbix__check_deploy" \
  --no-session-persistence \
  --max-turns 8
