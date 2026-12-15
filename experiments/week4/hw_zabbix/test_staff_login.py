"""공개 주소 운영팀 로그인(/console/auth/staff) 테스트: 맞으면 200, 틀리면 401, 주소당 5번 틀리면 5분 잠금.

실행: python test_staff_login.py   (통과하면 "모두 통과")
"""
import base64
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
os.environ["ORDER_DATA_DIR"] = tempfile.mkdtemp(prefix="hw_login_")

from fastapi.testclient import TestClient  # noqa: E402

import console_api  # noqa: E402
import order_api  # noqa: E402

api = TestClient(order_api.app)
URL = "/console/auth/staff"
PW = "correct-horse-battery"


def basic(user, pw):
    return {"Authorization": "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()}


def ip(a):
    return {"X-Forwarded-For": a}


# 비밀번호를 아직 안 정했으면 누구도 못 들어간다
assert api.get(URL, headers={**basic("staff", PW), **ip("1.1.1.1")}).status_code == 401
console_api._login_fails.clear()

# 짧은 비밀번호는 거절, 저장 파일은 600, 출력에 비밀번호 없음
r = subprocess.run([sys.executable, str(HERE / "set_staff_login.py")], input="short", text=True, capture_output=True)
assert r.returncode != 0
r = subprocess.run([sys.executable, str(HERE / "set_staff_login.py")], input=PW + "\n", text=True, capture_output=True)
assert r.returncode == 0 and PW not in r.stdout + r.stderr, r
f = Path(os.environ["ORDER_DATA_DIR"]) / "staff_login.json"
assert oct(f.stat().st_mode & 0o777) == "0o600" and PW not in f.read_text()

# 머리글 없음 → 401 + 브라우저 로그인 창
r = api.get(URL, headers=ip("1.1.1.1"))
assert r.status_code == 401 and r.headers["www-authenticate"].startswith("Basic")
assert api.get(URL, headers={**basic("staff", PW), **ip("1.1.1.1")}).status_code == 200
assert api.get(URL, headers={**basic("admin", PW), **ip("1.1.1.1")}).status_code == 401
assert api.get(URL, headers={"Authorization": "Basic !!!", **ip("1.1.1.1")}).status_code == 401

# 한 주소에서 5번 틀리면 맞는 비밀번호도 5분 동안 429. 다른 주소는 그대로
console_api._login_fails.clear()
for i in range(4):
    assert api.get(URL, headers={**basic("staff", f"x{i}"), **ip("2.2.2.2")}).status_code == 401
assert api.get(URL, headers={**basic("staff", "x4"), **ip("2.2.2.2")}).status_code == 401  # 5번째: 잠금 시작
r = api.get(URL, headers={**basic("staff", PW + "!"), **ip("2.2.2.2")})
assert r.status_code == 429 and "잠겼" in r.text and int(r.headers["retry-after"]) > 250
assert api.get(URL, headers={**basic("staff", PW + "?"), **ip("2.2.2.2")}).status_code == 429
assert api.get(URL, headers={**basic("staff", PW), **ip("3.3.3.3")}).status_code == 200
# Caddy가 붙인 마지막 주소를 쓴다(앞에 끼워 넣은 가짜 주소로 잠금을 피할 수 없음)
assert api.get(URL, headers={**basic("staff", "y"), "X-Forwarded-For": "9.9.9.9, 2.2.2.2"}).status_code == 429

# 잠금이 끝나면 다시 된다
console_api._login_fails["2.2.2.2"] = (0, time.time() - 1)
assert api.get(URL, headers={**basic("staff", PW + "!"), **ip("2.2.2.2")}).status_code == 401
console_api._login_ok.clear()
assert api.get(URL, headers={**basic("staff", PW), **ip("2.2.2.2")}).status_code == 200
assert "2.2.2.2" not in console_api._login_fails  # 맞히면 틀린 횟수를 지운다
# 이미 확인한 머리글(빠른 길)로 맞혀도 틀린 횟수를 지운다 (12-15 공개 시험에서 찾은 버그)
for i in range(2):
    api.get(URL, headers={**basic("staff", f"z{i}"), **ip("4.4.4.4")})
assert console_api._login_fails["4.4.4.4"][0] == 2
assert api.get(URL, headers={**basic("staff", PW), **ip("4.4.4.4")}).status_code == 200
assert "4.4.4.4" not in console_api._login_fails
print("모두 통과")
