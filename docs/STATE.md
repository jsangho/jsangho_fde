# STATE

## 지금 하는 일
- [강의] Afterbell(4강 숙제, `experiments/week4/hw_zabbix/`) 이어서 개발. 최종발표가 남아 있다(12-16 발표 끝). 시연 장애 173·174·177, 겹침 정책 per_incident, 지급 0.
- [강의] 12-18 총괄 Agent(고민 3) + 개발 Agent(고민 1) + 고객 안내 + 가게·라이더 연락 Agent 구현: `agent/ask_lead.sh` → A2A로 장애 조사(9002)·보상(9003)·배포(9004)·개발(9005)·고객 안내(9006)·연락(9007). 전체 실행 86초(7번 맡김), 가용 메모리 최소 718MB. README "총괄 Agent", "개발 Agent", "고객 안내 Agent", "가게·라이더 연락 Agent" 절. 에이전트 순서(사용자): 개발 → 고객 안내 → 가게·라이더 연락 → 총괄 화면 버튼.
- [강의] 12-18 주문 API 메모리 부족 발견·수정·배포(주문 16만 건에서 OOMKilled 6번 → 09:24 배포 뒤 43~48MB/160MB, 재시작 0). 조사 Agent find_affected 정상. 로컬 테스트 9개 파일 통과.
- [프로젝트] 백엔드는 `apps/event_desk/` + `core/`. 테스트 34개 파일 통과. 채점 기준 세트 v9 0.960~0.968, 검증 세트 v9 0.977, 채택 버전 미정.
- [과제] Few-NERD 종료(test exact F1 0.621). HelpSteer2 명세 대기, 과제 API 키 없음.

## 다음 할 일
1. [강의] 총괄 밑 에이전트 4개 + 총괄 버튼 배포 끝, 시험 오해·겹침 설명 다듬음. 사용자가 운영 화면(SSH 터널 또는 /staff)에서 "총괄 보고 받기" 눌러 보기. `docker inspect hwzbx-order-api`로 OOM·재시작 지켜보기.
2. [강의] hermes crontab 등록(12-18): 매일 03:30(서버 시계, KST 04:30) `server/rotate.sh`, `@reboot` 90초 뒤 `a2a/start.sh`. 재부팅 자동 켜기는 실제 재부팅으로 확인 안 함. 실제 운영 안 함(사용자) → 발표 뒤 정리 때 이 두 줄도 지움(`crontab -e`).
3. [강의] 최종발표 자료 12-18판 https://claude.ai/artifact/Y8FjgQvEkw3y4fTyD1am3p (16장, 원본 유지). 사용자 확인 대기. 남은 후보: 배차 지연 판정을 시간대·날씨별 분포로.
3-1. [발표 도구] `ppt/` 폴더(12-18): 아웃라인 스킬 `/code-to-outline`, 시안 스킬 `/ppt-variants`, 도구(캡처·넘침 검사·아이콘·차트·녹화·발표 시간·PDF·QR). 12-18 자료 16장 넘침 없음, 발표 약 11.6분(시연 2분 포함), PDF·노트 PDF·대본·공개 화면 녹화는 `ppt/decks/afterbell-1218/export/`(git 제외). 12-18 커밋·푸시.
3-2. [PC 이전] 12-22 새 PC(`/home/jsh/project/jsangho_fde`)에 복원: 프로젝트 3개의 git 밖 파일, `.ssh`(ssh hermes 확인). `venv`·`node_modules` 설치, 화면 빌드, 백엔드 테스트 34개 통과. sunil_sant·cloud.jsangho.all도 설치·테스트 완료(kayfabe 1개 실패, 설치와 무관). Docker Desktop·k3s 설치, cloud 로컬 스택(backend·auth·pgadmin) 기동 확인(실제 Supabase DB에 연결됨, 로컬 작업이 DB를 바꿀 수 있음). 다른 프로젝트의 Claude 메모리와 접속 설정(cloudflared, kube, docker 등)도 복원. agentgames-eval·git-bundles·sunil_backup·restore-*는 복원 안 함(사용자 결정). 백업 zip은 삭제함(12-22).
4. [강의] 최종발표 뒤 정리: hermes `claude auth logout`, A2A 서버 끄기(`kill $(cat ~/hw_zabbix/a2a/{server,rules,dev,cs,partner,lead}.pid)`), Agora 리스너 끄기, /staff 닫기 또는 gateway JWT, reset_demo.
5. [프로젝트] 브라우저로 화면 점검(운영 `/event/`, 손님 `/my`, 승인, 평가표). 사용자 확인 필요.
6. [프로젝트] 채점 기준 세트 남은 오류(sc-012, sc-051) 정리, 채택 버전 정하기.

## 막힌 점
- [강의] hermes 메모리 2GB, 가용 약 840MB. 총괄 질문 중에는 claude 프로세스 둘(총괄, 조사)이 함께 돈다.
- [프로젝트] 브라우저 점검 안 함. 분류·채점 정답은 사람 검토 없음. 채점 루브릭 해석이 v5 문서에 미반영.

## 실행 방법
- [강의] 4강 로컬 테스트: `cd experiments/week4/hw_zabbix && for t in test_*.py; do ../../../venv/bin/python $t; done` (각 `모두 통과`)
- [강의] 서버: `ssh hermes`, `cd ~/hw_zabbix/server && docker compose ps`. 총괄: `~/hw_zabbix/a2a/start.sh` 후 `~/hw_zabbix/agent/ask_lead.sh "질문"`
- [프로젝트] 화면 빌드 `cd frontend && npm run build`, 서버 `cd backend && uvicorn core.app:app --reload`
- [프로젝트] 테스트: `for f in backend/tests/test_*.py; do venv/bin/python $f; done` (각 `모두 통과`)
- [과제] Few-NERD: `venv/bin/python experiments/week1/llm_assignment/fewner/run_fewner.py --split dev --prompt v5 --name <이름>` (test 재실행 금지)
- API 키: `.env`의 CLAUDE_API_KEY (값은 출력·기록 금지).
