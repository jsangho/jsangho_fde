#!/usr/bin/env bash
# 실습 06 · MCP 서버 · 가상환경(venv) 만들고 패키지 설치 (macOS · Linux)
# 실행:  bash setup.sh
set -e
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt

if [ ! -f .env ]; then
  cp .env.example .env
  token=$(grep '^MCP_TOKEN=' ../backend/.env 2>/dev/null || true)
  if [ -n "$token" ]; then
    sed -i.bak "s|^MCP_TOKEN=.*|$token|" .env && rm -f .env.bak
    echo ".env 를 만들고 backend 의 MCP_TOKEN 을 복사했습니다."
  else
    echo ".env 를 만들었습니다. backend .env 와 같은 MCP_TOKEN 을 넣으세요."
  fi
fi
echo "설치 완료. 실행:  source .venv/bin/activate && python server.py"
