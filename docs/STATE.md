# STATE

## 지금 하는 일
- [강의] 3강 숙제: 설계서 "배달앱 주문 운영 AX" 완성(클로드챗 문서, 이 폴더에는 없음). 금요일(12-18)까지 제출.
- [강의] 4강 숙제 01~04 완료: hermes에 Zabbix 7.0 + 가짜 주문 API, MCP 2개, 서버 안 Claude Code가 MCP만으로 조회(질문 3개 정답). 장애 사유 3가지, 보상 콘솔(결정 우선, PIN 승인, 5분 발송 대기), 배포 점검(deploy.sh), Zabbix 대시보드. 시연 순서는 README. `experiments/week4/hw_zabbix/README.md`
- [강의] 저녁 피크 시나리오(12:35~12:55): 배차 지연 173(9분 50초, 57명), 결제 오류 174(4분 10초, 21명, 173과 겹침 3명), 가게 접수 오류 177(4곳, 46명). 겹침 정책 max_per_customer(policy.json). 25·87·89·91은 목록에서만 숨김. 지급 안 함.
- [강의] A2A 추가(3강 실습 07 구조): deploy.sh가 멈춤·되돌리기 판정이면 A2A로 장애 조사 Agent(hermes 127.0.0.1:9002, ask.sh)에 조사 요청. 실제 2건 보고 정확. `a2a/`, `test_a2a.py`.
- [프로젝트] 백엔드는 `apps/event_desk/` + `core/`. 테스트 34개 파일 통과. 채점 기준 세트 v9 0.960~0.968, 검증 세트 v9 0.977, 채택 버전 미정.
- [과제] Few-NERD 종료(test exact F1 0.621). HelpSteer2 명세 대기, 과제 API 키 없음.

## 다음 할 일
1. [강의] 3강 설계서(챗 문서) 제출, 발표 준비. 시연: 콘솔 `ssh -L 8090:127.0.0.1:8090 hermes` → localhost:8090/console (장애 173·174·177, 상담원 PIN은 서버 /data/pin_김상담), Agent `~/hw_zabbix/agent/ask.sh "질문"`, 장애 `fault.py`.
6. [강의] 발표 뒤로 미룸(2026-12-15 결정): 총괄 Agent는 만들지 않고 README 다음 단계 계획으로 둠. 외부 공개는 발표 뒤 결정, 할 때 ① 강의 서버(hermes) 말고 기존 인프라(Cloudflare Tunnel 쪽)로 옮김 ② 로그인은 gateway.jsangho.cloud JWT ③ 공개용은 지급 버튼 없는 읽기 전용. 하위 도메인은 시스템 이름(Afterbell)에 맞춤. 발표 뒤 hermes `claude auth logout`, A2A 서버 끄기 `kill $(cat ~/hw_zabbix/a2a/server.pid)`.
2. [강의] 장애 시간대 역산(`zabbix.get_outage_window`, 실패율 > 0 연속 구간)으로 이벤트 25 = 53건·38명 확인. 설계서에는 챗이 반영함.
3. [강의] 숙제 고민 항목(개발·배포·총괄 Agent 협업)은 설계서 4강 절로 정리돼 있음. 제출 전 확인.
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
