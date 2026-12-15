"""4강 실습 05 · 일부러 실패하는 테스트 (CI 실패 · 로그 분석 실습용)

평소에는 건너뜀(skip). 환경 변수 FAIL_DEMO=1 일 때만 실행되어 실패한다.
  로컬:    FAIL_DEMO=1 pytest -v        (PowerShell: $env:FAIL_DEMO="1"; pytest -v)
  GitHub:  Settings → Secrets and variables → Actions → Variables 에 FAIL_DEMO = 1

시나리오: 기획에서 "Task 이름은 50자까지" 규칙이 새로 생겼는데
          테스트만 먼저 추가되고 API는 아직 고치지 않은 상황.
"""
import os

import pytest

pytestmark = pytest.mark.skipif(os.getenv("FAIL_DEMO") != "1", reason="FAIL_DEMO=1 일 때만 실행")


def test_title_max_length(client):
    res = client.post("/api/tasks", json={"title": "가" * 51})
    assert res.status_code == 422  # 지금 API는 201 을 돌려줘서 실패
