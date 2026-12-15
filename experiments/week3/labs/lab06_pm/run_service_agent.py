"""실습 06 서비스 안 에이전트: 규칙 모드로 한 번 → LLM 설정(haiku, Anthropic OpenAI 호환 주소) → 같은 질문 + Task 등록 제안·승인.
키는 프로젝트 .env의 CLAUDE_API_KEY를 읽어 backend에 넣고(암호화 저장) 출력하지 않는다.
실행: ../../../../venv/bin/python run_service_agent.py
"""
import json
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[4] / ".env")
API = "http://localhost:4000/api"
c = httpx.Client(timeout=90)
tok = c.post(f"{API}/auth/login", json={"loginId": "admin", "password": "admin1234"}).json()["token"]
H = {"Authorization": f"Bearer {tok}"}


def ask(msg, history=None):
    r = c.post(f"{API}/agent/chat", headers=H, json={"message": msg, "projectId": "p1", "history": history or []})
    d = r.json()
    print(f"\nQ: {msg}\n[{r.status_code} · {d.get('mode')}] {d.get('reply')}")
    if d.get("proposal"):
        print("  제안:", json.dumps(d["proposal"], ensure_ascii=False))
    return d


print("=== 1) LLM 없이 (규칙 모드)")
ask("프로젝트 A 진행 현황 알려줘")

print("\n=== 2) LLM 설정: Claude haiku")
r = c.put(f"{API}/settings/llm", headers=H, json={
    "provider": "anthropic", "model": "claude-haiku-5-5", "baseUrl": "https://api.anthropic.com/v1",
    "apiKey": os.environ["CLAUDE_API_KEY"], "temperature": 1, "useInAgent": True, "allowTools": True, "saveHistory": False})
print("설정 저장:", r.status_code, r.json())
print("저장된 키(가려짐):", c.get(f"{API}/settings/llm", headers=H).json()["apiKey"][:6] + "…")

ask("프로젝트 A 진행 현황 알려줘")
ask("지금 진행 중인 Task 중에 진행률이 가장 낮은 건 뭐야?")
d = ask("프로젝트 A에 '로그인 API 테스트 작성' Task 등록해줘. 마감은 다음 주 수요일")
if d.get("proposal"):
    print("\n=== 3) 사람이 승인 → 등록")
    r = c.post(f"{API}/agent/approve", headers=H, json=d["proposal"])
    t = r.json()
    print(r.status_code, {k: t.get(k) for k in ("title", "status", "createdBy", "isNew", "description")})
