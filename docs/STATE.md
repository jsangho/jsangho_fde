# STATE

## 지금 하는 일
- [강의] 3강 숙제: 설계서 "배달앱 주문 운영 AX" 완성(클로드챗 문서, 이 폴더에는 없음). 발표는 12-16 15:00.
- [강의] 4강 숙제 01~04 완료: hermes에 Zabbix 7.0 + 가짜 주문 API, MCP 2개, 서버 안 Claude Code가 MCP만으로 조회(질문 3개 정답). 장애 사유 3가지, 보상 콘솔(결정 우선, PIN 승인, 5분 발송 대기), 배포 점검(deploy.sh), Zabbix 대시보드. 시연 순서는 README. `experiments/week4/hw_zabbix/README.md`
- [강의] 겹친 장애 시나리오(12:35~12:55): 배차 지연 173(9분 50초, 57명), 결제 오류 174(4분 10초, 21명, 173과 겹침 3명), 가게 접수 오류 177(4곳, 46명). 겹침 정책 per_incident(장애마다 따로, 12-16 발표 전 변경, hermes 백업 ~/hw_zabbix/policy.json.bak-20261216). 25·87·89·91은 목록에서만 숨김. 지급 안 함.
- [강의] A2A 추가(3강 실습 07 구조): deploy.sh가 멈춤·되돌리기 판정이면 A2A로 장애 조사 Agent(hermes 127.0.0.1:9002, ask.sh)에 조사 요청. 실제 2건 보고 정확. `a2a/`, `test_a2a.py`.
- [프로젝트] 백엔드는 `apps/event_desk/` + `core/`. 테스트 34개 파일 통과. 채점 기준 세트 v9 0.960~0.968, 검증 세트 v9 0.977, 채택 버전 미정.
- [강의] 실습 다시 하기(12-15): 3강 02·03·04·05·07·08, 4강 Agora(@afterbell, 리스너), 예제 08·09·10 완료. OpenRouter 키 만료라 haiku·로컬 임베딩으로 대체. 체크리스트 `experiments/LECTURE_CHECKLIST.md`.
- [과제] Few-NERD 종료(test exact F1 0.621). HelpSteer2 명세 대기, 과제 API 키 없음.

## 다음 할 일
1. [강의] 오늘 15:00 발표. 발표용 자료는 디자인 수정본 https://claude.ai/artifact/5YWrcj2vvw2nuQznAF1FvQ (13장, 등급 차트·흐름선·단어 끊김 정리). 원본 https://claude.ai/artifact/8JQjQVXMh1NW3kmg7BW5UR 은 그대로 둠. 대본 https://claude.ai/artifact/DWzgMMJD2XEgVf8WidPgQ2 (약 5분, 자료로만 발표, 시연 없음. 12번은 "실제 서버 흐름", 13번은 느낀 점·다음 단계). 서버 점검·리허설 12-16 10:20 정상. 발표 뒤 고민 1·3 구현 여부 결정, Kaggle 배달 분포를 부하 생성기에 적용(분석만 함, hw_zabbix README "배달 시간 분포 분석", 정할 것 5가지). 배차 지연 판정을 고정 40분 대신 시간대·날씨별 평상시 분포 기준으로 바꾸기.
2. [강의] 실습 06 완료. 3강 01 완료(12-16, loss 2.105→1.770, `lab01_finetune/RESULT.md`). 4강 실습 02(머지·배포)는 안 함. @youngrock A2A는 무응답 failed(다시 보낼지 결정). 발표 뒤 리스너 끄기 `kill $(cat ~/agora-listener/listener.pid)`.
3. [강의] afterbell.jsangho.cloud 공개 중: 로그인 없으면 읽기 전용, `/staff` 로그인(비밀번호 hermes ~/afterbell_staff_password)하면 지급 가능. 고객별로 빼고 지급(체크박스+사유) 배포. /staff 주소당 5번 틀리면 5분 잠금. 12-16 10:17 점검: 173·174·177 모두 지급 0(처음 상태), 컨테이너·Zabbix·A2A·리스너·공개 주소 정상. 총괄 Agent·인프라 이전·gateway JWT는 발표 뒤. 발표 뒤 hermes `claude auth logout`, A2A 서버 끄기, /staff 닫기(JWT 전까지). 숙제 고민 항목은 설계서 4강 절, 제출 전 확인.
4. [프로젝트] 브라우저로 화면 점검(운영 `/event/`, 손님 `/my`, 승인, 평가표). 사용자 확인 필요.
5. [프로젝트] 채점 기준 세트 남은 오류(sc-012, sc-051) 정리, 채택 버전 정하기. 요청 기록·legacy-html 정리 여부 결정.

## 막힌 점
- [강의] hermes 메모리 2GB, 설치 후 가용 약 915MB. Hermes Agent의 LLM 설정(키, 모델)은 아직 안 봤다.
- [프로젝트] 브라우저 점검 안 함. 분류·채점 정답은 사람 검토 없음. 채점 루브릭 해석(펜션, 모임, 장비 없음)이 v5 문서에 미반영.

## 실행 방법
- [강의] 4강 로컬: `cd experiments/week4/hw_zabbix && ../../../venv/bin/python test_local.py`, `make_sample.py`, `check_mcp.py --fake`
- [강의] 서버: `ssh hermes`, `cd ~/hw_zabbix/server && docker compose ps`. 장애: `docker exec hwzbx-order-api python fault.py error|none`
- [프로젝트] 화면 빌드 `cd frontend && npm run build`, 서버 `cd backend && uvicorn core.app:app --reload`
- [프로젝트] 테스트: `for f in backend/tests/test_*.py; do venv/bin/python $f; done` (각 `모두 통과`)
- [프로젝트] 채점(v8): `venv/bin/python experiments/week1/llm_work/eval/eval_score_plan.py --name <이름> --module llm_scoring_plan_v8 --data experiments/week1/llm_work/eval/scoring_eval.jsonl --workers 3`
- [과제] Few-NERD: `venv/bin/python experiments/week1/llm_assignment/fewner/run_fewner.py --split dev --prompt v5 --name <이름>` (test 재실행 금지)
- API 키: `.env`의 CLAUDE_API_KEY (값은 출력·기록 금지).
