# 4강 예제 09 · CI/CD 로컬 테스트 (2026-12-15)

강의 `example/09`의 `app/`, `tests/`를 복사해 로컬 `.venv`에서 pytest만 돌렸다(LLM 없음). GitHub Actions·서버 배포는 4강 실습 02에서 이미 함(`.github/workflows/deploy.yml`).
- 평소: 7 passed, 1 skipped
- `FAIL_DEMO=1`: `test_title_max_length` 실패(51자 제목에 201, 기대 422) — 일부러 실패하는 실습
- 고침: `app/main.py` TaskCreate.title에 `max_length=50` → `FAIL_DEMO=1`에서도 8 passed
실행: `cd experiments/week4/lab_cicd && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && FAIL_DEMO=1 .venv/bin/python -m pytest -q`
