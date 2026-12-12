# STATE

## 지금 하는 일
- [프로젝트] 백엔드를 `apps/event_desk/`(앱 하나) + `core/`(앱 연결)로 옮겼다. 테스트 34개 파일 통과. 백엔드 규칙은 `backend/CLAUDE.md`.
- [프로젝트] 채점 목표 0.95(최소)·1.00(최종). 기준 세트 v9 0.960~0.968, 검증 세트 v9 0.977. 채택 버전은 미정.
- [과제] Few-NERD 종료(test exact F1 0.621). HelpSteer2 명세 대기, 과제 API 키 없음.
- [강의] 4강 실습 02 배포 완료: master push → GitHub Actions → hermes 서버(`ssh hermes`)의 `deploy/` 확인용 앱. 주소는 `deploy/ops.sh status`

## 다음 할 일
1. [프로젝트] 브라우저로 화면 점검(운영 `/event/`, 손님 `/my`, 승인, 평가표). 자동 브라우저가 없어 사용자 확인이 필요하다.
2. [프로젝트] 빈 자리(grpc, websocket, orm, pg, mappers, dto, value_objects, alembic)는 실제 코드가 생길 때 채운다.
3. [프로젝트] 요청 기록(backend/logs/requests.jsonl의 test_sec_a 136개)과 frontend/legacy-html 정리 여부 결정.
4. [프로젝트] 채점 기준 세트 남은 오류(sc-012, sc-051) 정리, 채택 버전 정하기.
5. [과제] 과제용 키 준비 후 HelpSteer2 착수(명세 필요).

## 막힌 점
- [프로젝트] 브라우저 점검은 아직 안 했다. 테스트와 서버 경로 확인까지만 했다.
- [프로젝트] 분류·채점 정답은 AI 판단 기준이고 사람 검토가 없다.
- [프로젝트] 채점 루브릭 해석(펜션, 모임, 장비 없음)은 승인됐으나 v5 루브릭 문서에는 아직 반영되지 않았다.

## 실행 방법
- [프로젝트] 화면 빌드: `cd frontend && npm run build` (frontend/out 생성)
- [프로젝트] 서버: `cd backend && uvicorn core.app:app --reload` (운영 `/event/`, 손님 `/my`)
- [프로젝트] 운영자 비밀번호: `venv/bin/python backend/scripts/set_staff_password.py`
- [프로젝트] 테스트: `for f in backend/tests/test_*.py; do venv/bin/python $f; done` (각 파일 `모두 통과`, 종료 코드 0)
- [프로젝트] 분류(경계): `venv/bin/python experiments/week1/llm_work/eval/eval_cls.py --name <이름> --module llm_cls_v2 --data experiments/week1/llm_work/eval/cls_boundary90.jsonl`
- [프로젝트] 채점(v8): `venv/bin/python experiments/week1/llm_work/eval/eval_score_plan.py --name <이름> --module llm_scoring_plan_v8 --data experiments/week1/llm_work/eval/scoring_eval.jsonl --workers 3`
- [프로젝트] 평가 페이지 갱신: `venv/bin/python experiments/week1/llm_work/eval/gen/build_report.py`
- [과제] Few-NERD 최종: `venv/bin/python experiments/week1/llm_assignment/fewner/run_fewner.py --split dev --prompt v5 --name <이름>` (test 재실행 금지)
- API 키: `.env`의 CLAUDE_API_KEY (값은 출력·기록 금지).
