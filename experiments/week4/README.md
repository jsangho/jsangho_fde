# week4 · FDE 특강 4강 (Multi Agent와 CI/CD) 실습

슬라이드: https://escon1004.github.io/fde-lecture/slides/4/

## 실습 02 · Agentic CI/CD (2026-12-12 완료)

master에 push하면 GitHub Actions가 SSH로 서버(`ssh hermes`)에 접속해 `deploy/` 컨테이너를 다시 빌드하고 띄운다.

파일은 저장소 루트에 있다. GitHub Actions는 루트의 `.github/workflows/`만 읽으므로 이 폴더로 옮기지 않는다.

- `.github/workflows/deploy.yml`: 배포 워크플로 (master push, 수동 실행)
- `deploy/`: 확인용 앱(`app.py`), `Dockerfile`, `docker-compose.yml`(프로젝트 이름 `fde`, 127.0.0.1:8080)
- `deploy/ops.sh`: 설정 바꾸기 (`status`, `domain <도메인>|ip`, `folder <서버 경로>`, `host <IP>`)

서버 쪽 설정: Docker·compose 설치, Caddy가 :80 → 127.0.0.1:8080, 방화벽 80·443 허용.
GitHub Secrets: `SSH_HOST`, `SSH_USER`, `SSH_PRIVATE_KEY`(배포 전용 키 `~/.ssh/github_actions_deploy`).

## 실습 03 · 메모리 구현하기 (`lab03_memory/`)

- `memory_agent.py`: create_agent + 단기(SqliteSaver) + 장기(SqliteStore, 로컬 임베딩) + 요약(SummarizationMiddleware) + Scratchpad(NOTES.md)
- `vector_pitfall.py`: 유사도 순서가 시간 순서가 아니라는 함정과 고치는 방법 (API 호출 없음)
- `headless_llm.py`: API 키 없이 `claude -p --model haiku`(Claude 구독)를 LangChain 채팅 모델로 쓰는 연결. 기본값. API 키가 생기면 `LAB03_LLM=api`
- `demo.py`: 단기·장기·다시 켜기·Scratchpad·요약 확인 (호출 약 20번, 10분 남짓). `--fresh`로 처음부터, `--only-summary`로 요약만
- 결과: `demo_run.log`(8/9, 요약 미발생) → 요약 기준을 메시지 수로 바꾼 뒤 `demo_run_summary.log`(2/2). 고치기 전 기록은 `demo_run_v1.log`(7/8)

실행 (프로젝트 루트에서):

```
venv/bin/python experiments/week4/lab03_memory/vector_pitfall.py
venv/bin/python experiments/week4/lab03_memory/demo.py --fresh
```
