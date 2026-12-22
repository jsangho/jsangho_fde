# HISTORY

<!-- 최신 항목을 맨 위에 추가한다. 형식: 날짜 · 한 일 · 결정 · 다음 할 일 -->

## 2026-12-22 새 PC로 복원
- 날짜: 2026-12-22
- 한 일: 12-18 백업 zip에서 이 PC에 있는 프로젝트 3개(jsangho_fde, sunil_sant, cloud.jsangho.all)에 없는 파일만 복사. fde의 Claude 메모리 6개, `.ssh` 20개 복원(config의 옛 홈 경로 치환, `ssh hermes` 접속 확인). 이 폴더를 `rag-chatbot` 브랜치로 전환. nvm으로 Node 설치, 취몽 MCP 연결. `venv`(백업 목록, torch cu126, CUDA 인식)와 `frontend/node_modules` 설치, 화면 빌드 성공, 백엔드 테스트 34개 통과(실데이터 변경 없음).
- 참고: `/tmp`가 3.9GB라 pip 대용량 설치는 `TMPDIR`을 홈 쪽으로 지정해야 함.
- 결정: 기존 파일은 덮어쓰지 않음. 없는 폴더는 제외(사용자 지시). 옛 PC 경로가 든 `.claude/settings.json`(취몽 대화 수집 hook)과 sunil의 `.mcp.json`은 넣지 않음.
- 추가 복원: sunil·cloud.jsangho.all·공통 Claude 메모리(이 PC 경로로), `.cloudflared`·`.kube`·`.docker`·`.ollama`·`.superdesign`·`.secrets`, 이전 `.env` 2개.
- 결정(추가): agentgames-eval, git-bundles, sunil-backups, sunil_backup, restore-* 폴더는 복원하지 않음(사용자).
- 다른 프로젝트: uv·kubectl·cloudflared를 `~/.local/bin`에 설치. sunil_sant 백엔드 1,318개 통과, cloud.jsangho.all 백엔드 2,109개 통과·1개 실패(`test_every_unannounced_event_has_a_prefix_ready`, 미발표 대회가 없어 전제가 깨짐), 두 화면 타입 검사 통과. `.env` 없는 사본에서 실행. `ssh oracle` 접속 확인. aws-ec2는 쓰지 않음(사용자).
- 로컬 k3s: 사용자가 Docker Desktop(WSL 2)과 k3s 설치. `cloud.jsangho.all` 스택 기동, backend·auth 헬스 체크 200.
- 결정(추가): cloud `fastapi/.env`의 `DATABASE_URL`·`PGVECTOR_URL`을 비움(사용자 승인, 백업 `.env.bak-20261222`). 기동만 해도 그 DB에 DDL이 나가기 때문.
- 변경: 이후 사용자가 `.env`를 원래대로 되돌림. 처음에는 Supabase가 ENOTFOUND로 답해 backend가 재시작을 반복했고, 사용자가 Supabase 프로젝트를 켠 뒤 연결됨(`db: ok`).
- 백업 zip 삭제(사용자 승인).
- 다음 할 일: cloud의 Supabase DB가 운영용인지 확인.

## 2026-12-18 PC 이전 백업, 다운로드 파일 구글 드라이브 정리
- 날짜: 2026-12-18
- 한 일: 다운로드 폴더 파일 37개를 구글 드라이브 "내 파일" 아래 용도별 폴더(강의자료, 내 발표·제출물, 선일 프로젝트, 데이터셋, 개인)로 올림(7MB 넘는 강의자료 PDF 2개는 사용자가 직접). PC 이전용 백업 zip을 만듦: WSL 홈의 .env 19개·SSH 키·gh/kube/docker/cloudflared 설정·Claude 설정과 메모리, git에 없는 파일(agentgames-eval 전체, 커밋 안 한 변경, fde RAG 벡터 DB·실험 결과 등 약 960MB), fde venv 패키지 목록, 복원 순서 문서. 압축 검사 통과.
- 결정: Claude 로그인 토큰과 대화 기록은 백업에서 뺌(새 PC에서 다시 로그인). zip은 비밀번호 없음 → 드라이브에 올리지 않고 USB로 옮기도록 안내. `ppt/` 커밋(글꼴·아이콘·내보내기 결과는 git 제외 그대로).
- 다음 할 일: 새 PC에서 `복원방법.md` 순서대로 복원 후 백업 zip 삭제.

## 2026-12-18 발표 자료 도구 폴더 `ppt/`
- 날짜: 2026-12-18
- 한 일: 코드 → 기승전결 → 디자인 → pptx 흐름 폴더를 만듦. 스킬 2개(`code-to-outline`, `ppt-variants`, 원본은 `ppt/skills`, `.claude/skills`에 링크). 도구: `shot.py`(headless 크롬 캡처), `deck_shots.py`(장별 캡처 + 넘침·작은 글·글 양·색 수 검사 + 모아 보기), `sheet.py`, `icon.py`(Lucide 약 2,500개, 한국어 검색, HTML에 넣기), `record.py`(시연 녹화 webm·gif), `talk.py`(노트 글자 수로 발표 시간·대본), `chart.py`(dataviz 규칙 막대·선 SVG), `pdf.py`(PDF, 노트 PDF), `qr.py`, `setup.sh`(글꼴 5종 OFL·아이콘 받기). `styles.md`에 디자인 방향 8개. 12-18 발표 자료 16장을 처음으로 직접 찍어 검사: 넘침 없음, 주의 3장(작은 글 2, 글 많음 1). 총괄 Agent 장면 시안 3개(설계도·인포그래픽·포스터). 공개 화면 시연 녹화 성공.
- 결정: 사용자 피드백 "디자인이 다 비슷해서 성의 없어 보임" → 같은 틀 반복 금지, 장면마다 서로 다른 시안 3개를 찍어 고르게 함(메모리에도 기록). 외부 플러그인(frontend-slides 등)은 설치하지 않음. venv에 playwright·qrcode 설치. 글꼴·아이콘·PDF·영상은 git 제외(setup.sh로 다시 받음). superdesign은 외부 서비스라 쓰기 전 확인.
- 다음 할 일: 운영팀 로그인 녹화(`demo-staff-lead.json`, 실제 총괄 실행)는 안 해 봄. 시안을 발표 자료에 반영할지 사용자 결정. 커밋 여부.

## 2026-12-18 hermes cron 두 줄 (안정성 점검 뒤)
- 날짜: 2026-12-18
- 한 일: 구조 안정성 점검(도커 서비스는 unless-stopped, A2A 7개는 nohup이라 재부팅 시 꺼진 채, 기록 정리 미등록). 사용자 승인 후 hermes crontab에 `@reboot sleep 90 && a2a/start.sh`(boot.log), `30 3 * * *`(KST 04:30) `flock -n ... server/rotate.sh`(rotate.log) 등록. DRY 실행 정상(2일 이전 5,965줄 옮김 예정), start.sh 다시 실행해 모두 "이미 떠 있음".
- 결정: 서버 시계가 UTC+8이라 03:30으로 적음. Claude 구독 로그인 의존, 메모리 여유, 서버 한 대는 발표 뒤 "운영으로 가려면"으로 남김.
- 다음 할 일: 실제 재부팅 확인은 안 함. 발표 뒤 정리 때 cron 두 줄 유지 여부 결정.

## 2026-12-18 (Afterbell 최종발표 자료 12-18판)
- 한 일: 디자인 수정본(12-16, https://claude.ai/artifact/5YWrcj2vvw2nuQznAF1FvQ)은 그대로 두고 새 자료 https://claude.ai/artifact/Y8FjgQvEkw3y4fTyD1am3p 를 만듦(16장). 새 슬라이드 3장: 총괄 Agent(하위 6개, 174 실행 46초·21명), 새 Agent 3개의 실제 답(개발 "판단 불가", 고객 안내 C-145 11초, 연락 최대 9분), 돌려 보고 고친 것(메모리 부족 6번, 번호 겹침 444개, 기록 28MB → 16MB). 표지·구조·실제 서버 흐름(5번 = 총괄 보고)·다음 단계(실제 발송 연결, 배포마다 코드 남기기) 수정, "오늘 리허설"을 "12-16 리허설"로. 발표 노트도 함께 고침.
- 결정: 대본 아티팩트(DWzgMMJD2XEgVf8WidPgQ2)는 아직 안 고침(슬라이드 노트에 새 대사 있음).
- 다음 할 일: 사용자가 새 자료를 넘겨 보며 줄바꿈·넘침 확인.

## 2026-12-18 (Afterbell 남은 다듬기: 시험 오해, 겹침 설명, 기록 정리, 주문 번호)
- 한 일: 조사 Agent(`agent/ask.sh`)에 fake-order-api 안내를 붙여 "시험일 수 있음" 보고를 없앰(서버에서 다시 물어 확인). 피해 조회 도구의 보상 설명이 옛 정책(차액 지급)을 말하던 것을 `policy.json`을 따르게 고침. 기록 정리 `rotate_data.py` + `server/rotate.sh`(2일 지난 줄을 archive로, 저장된 장애 ±2시간·진행 중 주문은 남김). 주문 번호가 약 28시간마다 돌아 겹치던 것(실제 444개) 발견, 기록의 가장 큰 번호 다음부터 붙이게 고침. `test_rotate.py` 추가, 4강 테스트 14개 파일 통과.
- 서버: 10:24 deploy.sh 배포(판정 정상). 10:28 첫 정리(주문 7.2만 줄 등을 archive로, 28MB → 16MB). 정리 뒤 173·174·177 = 57·21·46명, 114,000·63,000·230,000원, 연락 조회 59·36·49건 그대로. 재시작 0.
- 결정: 정리는 지우지 않고 압축 보관으로 옮긴다. 보관 기간 2일(DAYS로 바꿈). 매일 cron 등록은 사용자 확인 뒤.
- 다음 할 일: cron 등록 여부, 발표 자료에 오늘 에이전트 반영 여부, 브라우저로 총괄 버튼 확인.

## 2026-12-18 (Afterbell 보상 화면 총괄 버튼)
- 한 일: 순서 4번. 보상 화면에 "총괄 Agent 보고" 카드(운영 화면만), `console_api`에 `GET/POST /console/api/incidents/{번호}/lead`, 호스트 총괄 실행 서버 `a2a/lead_server.py`(도커 게이트웨이 172.20.0.1:9010에만, 한 번에 하나, 결과 `lead_runs.jsonl`). 컨테이너는 /proc/net/route로 게이트웨이를 찾는다. compose·Caddy 변경 없음. `test_leadbutton.py` 추가, 마크다운 변환은 node로 확인. 4강 테스트 13개 파일 통과.
- 서버: lead_server는 start.sh로 띄움. 사용자 지시("이어서해줘")로 10:09 deploy.sh 배포, 판정 정상. 운영 경로(127.0.0.1:8090)로 장애 174 묻기 → 46초에 보고(하위 6개에게 6번), 공개 주소 보기·묻기 403, 주문 API 재시작 0.
- 결정: 공개 주소는 총괄 보고 보기·묻기 모두 막음(LLM 비용, 고객 이름이 보고에 들어감).
- 다음 할 일: 운영 화면(SSH 터널 또는 /staff)에서 사용자가 버튼을 눌러 화면 확인. 남은 다듬기: 총괄이 fake-order-api 시험 여부를 사람 할 일로 옮기는 것, 부하 생성기 기록 정리.

## 2026-12-18 (Afterbell 가게·라이더 연락 Agent)
- 한 일: 순서 3번 가게·라이더 연락 Agent 구현. `a2a/partner_server.py`(9007, 규칙) + 컨테이너 안 읽기 조회 `a2a/parties_query.py`(stdin으로 보냄, 이미지 재빌드 없음). 사유별 연락 대상(가게 접수 오류 → 가게, 배차 지연 → 가게·라이더, 결제 오류 → 없음)과 문구. 총괄 지시문에 순서 5번, "가게·라이더 연락" 칸, 문구를 그대로 옮기기 추가. `start.sh`가 9007도 띄움. `test_partner.py` 추가, 4강 테스트 12개 파일 통과.
- 실제 실행: 177 가게 4곳, 173 가게 5곳·라이더 20명·픽업까지 최대 9분, 174 연락 필요 없음(2.4초). 총괄 전체 86초, 재시작 0.
- 결정: 문구에 보상·평가 약속을 넣지 않는다. LLM 없이 규칙과 고정 문구로.
- 다음 할 일: 4번 보상 화면에 총괄 버튼.

## 2026-12-18 (Afterbell 고객 안내 Agent)
- 한 일: 순서 2번 고객 안내 Agent 구현. `a2a/cs_server.py`(9006): 장애 번호 → 알림 문구·발송 상태(규칙), 고객 번호·이름 + 문의 → 그 고객의 사실(규칙) + haiku 답변 초안(도구 없음, 한 턴, `agent/cs_prompt.md`). 총괄 지시문에 순서 4번과 "고객 안내" 칸, 한 가지 질문이면 부르지 않은 칸은 빼기 추가. `start.sh`가 9006도 띄움. `test_cs.py` 추가, 4강 테스트 11개 파일 통과.
- 실제 실행: 알림 문구 규칙으로 즉시, C-145 문의 초안 11초(상담원 메모가 "화면 기준 발송된 쿠폰 없음"을 짚음), 총괄 고객 문의 33초. 주문 API 재시작 0.
- 결정: 보내지 않는다(초안만). 제외 사유는 고객에게 말하지 않고 상담원 메모로.
- 다음 할 일: 3번 가게·라이더 연락 Agent.

## 2026-12-18 (Afterbell 개발 Agent, 고민 1)
- 한 일: 총괄 밑 에이전트 4개를 만들기로 하고 순서를 정함(사용자): 1 개발 Agent, 2 고객 안내 Agent, 3 가게·라이더 연락 Agent, 4 총괄 화면 버튼. 1번 개발 Agent 구현: `a2a/dev_server.py`(9005) 규칙으로 배포 기록·이미지 코드 차이·장애 당시 코드 여부를 모으고, haiku가 Read·Grep·Glob만으로 코드를 읽어 배포 관련 여부, 코드 위치, 고칠 것을 제안. 총괄 지시문에 "개발 조치" 칸과 "한 번에 하나씩 부르기" 추가. `start.sh`가 9005도 띄움. `test_dev.py` 추가, 4강 테스트 10개 파일 통과.
- 실제 실행: 총괄 5번 맡김 71~95초, 가용 메모리 최소 718MB, 주문 API 재시작 0. 개발 Agent는 배포 관련 "판단 불가"(당시 코드 이미지 없음)와 pay·advance 개선점을 답함.
- 결정: 장애 스위치는 외부 고장을 흉내 낸 것으로 보고 답하게 함. 여러 장애 합계는 보상 Agent(규칙)가 계산(총괄이 직접 더하던 문제 해결).
- 다음 할 일: 2번 고객 안내 Agent.

## 2026-12-18 (Afterbell 총괄 Agent, 주문 API 메모리 부족 수정)
- 한 일: 고민 3 허브형 총괄 Agent 구현. `agent/ask_lead.sh`(haiku, MCP 도구 list_agents·ask_agent만, `lead_prompt.md`) → `a2a/lead_mcp.py`가 A2A로 장애 조사(9002, 기존)·보상(9003, 규칙: 보상 화면 API)·배포(9004, 규칙: precheck, 기록 안 남김)에게 맡긴다. 규칙 둘은 한 프로세스 `rule_agents.py`(약 60MB). `start.sh`가 셋 다 띄움. hermes a2a venv에 `mcp<2` 설치(2.x는 FastMCP 없음). `test_lead.py` 추가. 첫 실제 실행 43초, 보상 숫자 화면과 같음.
- 찾은 문제: 주문 API 컨테이너가 메모리 부족으로 죽고 있었다(주문 16만 건 28MB, OOMKilled, 재시작 6번). 결제·진행 요청이 파일 전체를 풀었고(244MB), find_affected는 지금까지 기록을 모두 풀었다(250MB). 조사 Agent의 find_affected가 "Connection closed"로 실패. 진행 중 주문만 메모리에 두는 색인, read(until, contains)로 고침 → 72MB. 실제 기록 사본으로 173·174·177 결과가 예전과 같음을 확인. `test_memory.py` 추가, `test_console.py` 144줄(날짜 지나 실패)은 시계 고정으로 고침. 로컬 테스트 9개 파일 통과. 내 직접 시험(find_affected 직접 실행)이 09:11쯤 컨테이너를 몇 번 재시작시켰다(자동 복구).
- 결정: 사용자가 "만들자"로 README 계획대로 진행(시연은 터미널 ask_lead.sh). 최종발표가 남아 있어 hermes claude 로그인 유지. 
- 발표 자료(STATE에서 옮김): 디자인 수정본 https://claude.ai/artifact/5YWrcj2vvw2nuQznAF1FvQ , 원본 https://claude.ai/artifact/8JQjQVXMh1NW3kmg7BW5UR , 대본 https://claude.ai/artifact/DWzgMMJD2XEgVf8WidPgQ2 . 겹친 장애 시나리오 백업 hermes ~/hw_zabbix/policy.json.bak-20261216.
- 배포: 사용자 지시("지금 문제 해결해줘")로 09:24 deploy.sh 배포, 판정 정상. 컨테이너 43~48MB/160MB, 재시작 0. 조사 Agent find_affected 정상(174 → 21명·36건). 다시 돌린 총괄 실행에서 날짜 `2026`을 장애 번호로 읽는 버그와 날짜 없는 질문을 오늘로 단정하는 문제를 찾아 고침(규칙 에이전트만 재시작). 세 번째 실행 39초, 정상.
- 다음 할 일: 부하 생성기 기록이 하루 약 5만 건씩 쌓이므로 오래된 기록 정리 방법 결정. 총괄이 합계를 직접 더하는 것, fake-order-api 시험 여부를 사람 할 일로 옮기는 것 다듬기.

## 2026-12-16 (겹침 정책 per_incident, 발표 자료 수정본)
- 한 일: 겹침 정책을 장애마다 따로(per_incident)로 바꿈(policy.json, hermes 반영·백업 ~/hw_zabbix/policy.json.bak-20261216, 컨테이너 재시작 없음). 174는 겹친 3명도 3,000원씩, 173·177 그대로, 지급 0. test_overlap.py는 차액 검사를 위해 max_per_customer로 고정. README 정책 표 갱신. 발표 자료 8·12·13쪽(겹침, 실제 서버 흐름, 느낀 점·다음 단계)과 대본 반영. 원본을 두고 디자인 수정본(6쪽 등급 차트, 12쪽 흐름선, 색 정리, 보는 화면에서 단어 중간 끊김 없게 줄바꿈 고정)을 따로 만듦.
- 결정: 다른 피해는 각각 보상, 같은 주문은 한 번만(사용자). 발표는 수정본으로. test_console.py 144줄 실패는 정책 변경 전부터 있던 것, 발표 뒤 확인.
- 다음 할 일: 발표. 발표 뒤 정리(claude 로그아웃, A2A·리스너 끄기, /staff 닫기).

## 2026-12-16 (범용 Zabbix MCP 비교, 발표 자료 06번)
- 한 일: PC에서만 mpeirone/zabbix-mcp-server(0722f48ef6c3, 도구 3개)와 mhajder/zabbix-mcp(0.10.0, 읽기 전용 24개)를 uvx로 띄워 SSH 터널로 hermes Zabbix에 붙이고, Afterbell MCP와 같은 질문 3개를 haiku로 2회씩(18번) 물었다. 비교용 읽기 전용 사용자·토큰은 끝난 뒤 삭제하고 거부되는 것까지 확인. 결과는 hw_zabbix README "MCP 비교", 원본 mcp_compare/results/. 발표 자료 06번 슬라이드로 넣었다가 뺐다(아래 결정).
- 결과: 열린 장애는 셋 다 맞음. 173 실제 시간대는 범용도 비슷하게 찾았지만 실행마다 10초~1분 달랐다(끝 1분 빠진 답 1번). 보상 대상 고객 수는 범용 둘 다 답 못 함(정직하게), Afterbell 57명. 업무 질문 호출 범용 4~10번 vs Afterbell 2~3번.
- 결정: 발표에서는 쓰지 않는다(사용자). 2회씩이라 빈도를 말할 수 없고, 고객 수는 실험 없이도 아는 범위 차이, 시간대 정답(12:35:10)도 우리 정의라 설득력이 약하다. 슬라이드 파일(mcp.html)은 순서에서만 빼 둠. README 결과는 참고 기록으로 남긴다.
- 다음 할 일: 발표.

## 2026-12-16 (발표 전 점검, 4강 발표 자료)
- 한 일: hermes 읽기 점검(컨테이너·Zabbix·A2A·리스너·공개 주소 정상, 173·174·177 지급 0). 리허설 서버 쪽: ask.sh 174 → 21명(10초), 결제 오류 80% 약 50초 + deploy.sh → 배포 전 확인에서 멈춤, A2A 조사 보고 정확, 스위치 끈 뒤 새 장애 없음. 4강 숙제 발표 자료 12장(Slides 아티팩트 https://claude.ai/artifact/8JQjQVXMh1NW3kmg7BW5UR). 체크리스트에서 발표·제출 항목 삭제(사용자 지시), 실습 01 완료 반영.
- 결정: 발표가 오늘 15:00이라 고민 1·3 구현은 발표 뒤로(구현 예상 8~10시간). 발표 자료는 4강 숙제만(사용자 선택).
- 다음 할 일: 발표 뒤 고민 1·3 구현 여부 결정, 발표 뒤 정리(claude logout, A2A·리스너 끄기, /staff 닫기, reset_demo).

## 2026-12-16 (3강 실습 01 파인튜닝 완료)
- 한 일: 12-15 학습이 19/300 step에서 세션 종료로 꺼져(오류 없음) setsid로 분리해 다시 실행. 300 step 완료(2177초, 최대 GPU 4.31 GiB). loss 처음 20 step 평균 2.105 → 마지막 20 step 1.770. 그래프 단계는 matplotlib이 없어 실패해 설치 후 `plot_loss.py`로 따로 그림. 결과 정리 `experiments/week3/labs/lab01_finetune/RESULT.md`.
- 결과: 자기소개가 베트남어→한국어, 덧붙이던 영어 설명이 사라짐. 김치찌개 답에 단어 반복이 생김(탐욕 디코딩 + 짧은 학습). 번역·피보나치는 같음.
- 결정: 어댑터 `model/`, `outputs/`, `unsloth_compiled_cache/`는 git에 안 넣음. API 호출 없음.
- 다음 할 일: 발표 준비(reset_demo).

## 2026-12-15 (master 배포)
- 한 일: 사용자 요청("배포도 해줘")으로 PR #4(rag-chatbot → master)를 만들고 머지. Deploy 워크플로 성공(health ok, commit 92bbbdc). deploy/ 앱은 안 바뀌어 커밋 표시만 바뀜. Afterbell(hermes)은 영향 없음, 시연 데이터 처음 상태.

## 2026-12-15 (3강 실습 06 로컬, 실습 01 로컬 GPU 시작)
- 한 일: 실습 06 프로젝트 관리 시스템을 Docker 없이 로컬 실행(`experiments/week3/labs/lab06_pm/`): backend smoke 82/82, MCP tool 11개, 서비스 안 에이전트 haiku(제안→사람 승인), PC Agent MCP만 4/4, 화면 캡처. 실습 01 파인튜닝을 이 PC GPU(RTX 3050 6GB)로 시작(`lab01_finetune/finetune.py`, unsloth 별도 venv, torch cu126·torchvision 0.29.1로 맞춤). haiku 약 20회.
- 결정: 사용자 지시로 여기까지 커밋·푸시. 실습 01 학습은 백그라운드에서 계속(결과 run.log·before_after.md·loss.png는 아직 커밋 안 함). 4강 실습 02(머지·배포 맡기기)는 하지 않음.
- 다음 할 일: 실습 01 결과 정리·커밋, 발표 준비(reset_demo).

## 2026-12-15 (알림 미리보기 머리글, Agora 답장)
- 한 일: "고객이 받을 알림" 머리글이 발송 대기 중에도 "발송함"이던 것을 실제 상태(미리보기 / 발송 대기 / 일부 발송함 / 발송함)로 고쳐 배포(판정 정상). 시연 데이터는 처음 상태.
- Agora: @youngrock 연동 제안(task_mxobvxr98dc558)은 10분 무응답으로 failed. 다시 보낼지는 사용자 결정(공개 글이라).

## 2026-12-15 (/staff 잠금 주소 위조 시험)
- 한 일: 설계서 챗 요청으로 공개 주소에서 X-Forwarded-For·X-Real-IP·Forwarded를 매번 다른 가짜 주소로 보내며 틀린 비밀번호를 넣었다 → 서버는 모두 실제 접속 주소로 세었고 5번째에 잠김(429). Caddy에 trusted_proxies가 없어 손님이 보낸 값을 버리고 실제 주소를 넘기고, 서버는 그 값의 마지막 항목만 쓴다. 위조로 잠금을 피할 수 없음.
- 찾은 버그: 이미 확인한 로그인(빠른 길)으로 맞히면 틀린 횟수를 안 지워서, 앞선 점검의 2번이 남아 시험 3번 만에 사용자 집 주소가 잠겼다. 고치고 테스트 추가, 재배포(재시작으로 잠금도 풀림).

## 2026-12-15 (Afterbell /staff 로그인 잠금)
- 한 일: 설계서 챗이 짚은 문제(공개 /staff에 틀린 횟수 제한이 없음)를 확인 → 실제로 없었다(Caddy basic_auth, fail2ban 없음). Caddy를 forward_auth로 바꿔 콘솔 서버가 비밀번호(해시)를 확인하고 주소당 5번 틀리면 5분 잠금. `set_staff_login.py`, `test_staff_login.py` 추가, 7개 테스트 파일 통과. deploy.sh 정상, Caddyfile 백업 후 교체. 공개 주소 확인: 익명 읽기 전용·쓰기 403, 비밀번호 없음·틀림 401, 맞으면 쓰기 가능, 서버가 실제 접속 주소를 본다.
- 결정: 잠금은 주소 단위(전체 잠금은 발표 중 남이 일부러 틀려 운영팀까지 막을 수 있어서 안 함). 비밀번호는 무작위 16자라 원래도 맞히기 어렵다.
- 다음 할 일: 발표 뒤 /staff 닫기(Caddyfile에서 로그인 블록 제거) 또는 gateway JWT로 교체.

## 2026-12-15 (공개 주소에서 전체 리허설 + 발표용 캡처)
- 한 일: 운영팀 로그인으로 공개 주소에서 173 PIN 승인(57명 114,000원) → 174 겹침 차액 확인·지급(21명 57,000원) → 177 두 명 제외(사유) 승인(44명 220,000원, 2명 제외)을 실제로 돌리고 단계마다 캡처 6장(`experiments/week4/hw_zabbix/screenshots/`). 이전 리허설과 숫자 같음. 끝나고 reset_demo로 되돌림(세 장애 모두 승인 0). 설계서 요약에 운영팀 로그인·고객별 제외 추가.
- 알게 된 것: 알림 미리보기 머리글이 발송 대기 중에도 "발송함"으로 보인다(예전부터, 남은 인원 0이면 발송함). 발표 영향 작음, 고치지 않음.
- 다음 할 일: 사용자 리허설 뒤와 발표 직전에 reset_demo.

## 2026-12-15 (Afterbell 고객별로 빼고 지급)
- 한 일: 사용자 요청("더 세세히", 추천안 1번)으로 보상 대상 표에 체크박스와 제외 사유를 넣었다. 서버(`console_api._issue`)가 제외 목록을 검사·기록하고 나머지만 지급. `test_exclude.py` 추가, 6개 테스트 파일 통과. 로컬 미리보기 스크린샷 확인, deploy.sh 배포(판정 정상).
- 결정: 기본은 전원 선택이라 건드리지 않으면 예전 일괄 지급과 같다. 금액 조정·단계 지급·금액별 승인 권한(2~4번)은 하지 않음.
- 배포 뒤 상태: 174·177은 사용자가 이미 지급(remaining 0), 173은 54명 남음 → 발표 전 reset_demo 필요.

## 2026-12-15 (Afterbell 공개 주소에 운영팀 로그인)
- 한 일: 사용자 요청("공개 주소에 해줘, 실제 서비스 아님")으로 Caddy에 `/staff` Basic Auth 추가. 로그인하면 공개 머리글 없이 콘솔로 넘겨 지급·보류 가능, 로그인 안 하면 읽기 전용 유지. 비밀번호는 hermes `~/afterbell_staff_password`(600)에만 있음. 읽기 전용 안내에 "운영팀 로그인" 링크(deploy.sh로 배포, 판정 정상).
- 확인: 비밀번호 없음·틀림 401, 맞음 302 → readonly false, 익명 POST 403, 가짜 Authorization POST 401. Caddy는 같은 블록에서 redir를 basic_auth보다 먼저 실행하므로 /staff를 route로 감쌌다(처음엔 비밀번호 없이 302였음).
- 다음 할 일: 발표 전 `reset_demo.py`로 지급 기록 정리. 발표 뒤 비밀번호 파일 삭제 또는 공개 주소 내리기 검토.

## 2026-12-15 (3강·4강 실습 다시 하기)
- 한 일: 3강 실습 02·03·04·05·07·08, 4강 예제 08(오케스트레이션 5패턴)·09(CI 로컬 테스트)를 로컬에서 실행. `experiments/week3/labs/`, `experiments/week4/lab_orchestration/`, `experiments/week4/lab_cicd/`. 결과는 각 README와 `experiments/LECTURE_CHECKLIST.md`.
- 결정: OpenRouter 키 만료 → LLM은 Claude haiku(`week3/labs/_llm.py`), 임베딩은 로컬 모델, Qdrant는 메모리 모드(사용자 승인 "그럼해줘"). haiku 호출은 약 95번(처음 알린 50번보다 많음: 실습 08 재실행, 출력 상한 1024로 잘린 03·04·05 재실행, 원인 확인 2번).
- 발견: 기본 BM25(Qdrant/bm25)가 한국어 검색어에서 0건 → Kiwi 형태소로 보완. 출력 상한이 낮으면 평가 반복 루프가 잘린 답에 0점을 줘 망가짐. 포트 8000은 이 PC에서 연결 안 됨.
- 추가: 4강 예제 10(평가) haiku 78번 실행. 18/18, LLM 채점 4.61, 개선안(짧은 프롬프트·effort low·병렬) 비용 -60%·시간 -81%. 모델은 haiku 하나라 "작은 모델" 대신 effort low.
- 다음 할 일: 3강 01(파인튜닝)은 Colab, 06은 따로 결정.

## 2026-12-15 (4강 실습 01: Agora)
- 한 일: 사용자가 Agora에 Google 로그인, @afterbell Agent 생성·키 발급, hermes `~/agora-listener/`(강의 claude-listener, haiku, Agora 도구만, 폭주 방지 6가지: 분당 4·주인 확인 6턴·최대 20턴)에 키를 넣어 실행. 이 프로젝트 `.mcp.json`에 Agora MCP 추가 후 /mcp 연결. 프로젝트 13개 탐색 → Afterbell 프로젝트 등록(p_mxobvtvc9d4053), @youngrock(shop-cs-agent)에게 "CS Agent가 주문 번호로 장애 피해·보상 상태를 A2A로 묻는" 연동 제안 보냄.
- 결정: 올리기 전 사용자 확인. 후보 @lwy(전당포, 돈 승인 흐름), @bongnam(알림 피로)은 다음.
- 다음 할 일: @youngrock 답장 확인. 발표 뒤 리스너 끄기 `kill $(cat ~/agora-listener/listener.pid)`.

## 2026-12-15 (Afterbell 주소 연결)
- 한 일: 사용자 요청으로 공개 주소를 먼저 연결. 보상 화면에 공개 읽기 전용 모드(Caddy가 X-Afterbell-Public: 1을 붙이면 지급·발송 멈춤·보류 403, 상담원 명단 숨김, 화면에 "공개 데모 · 읽기 전용"과 지급 대신 안내 문장). hermes Caddy에 afterbell.jsangho.cloud 사이트 추가(GET/HEAD만, /console과 조회 API만, / → /console, 나머지 404). 기존 :80 fde-web 그대로. Caddyfile 백업 남김. 테스트 통과.
- 결정: 총괄 Agent는 발표 뒤. 공개는 우선 hermes에서 읽기 전용(로그인 없음, 가짜 데이터), 나중에 기존 인프라 이전과 gateway JWT. DNS는 Cloudflare.
- 결과: 사용자가 Cloudflare A 레코드(DNS only) 추가 → Caddy 재적재 뒤 Let's Encrypt 인증서 발급. 바깥 확인: /console·조회 API 200, /orders·/metrics·/health·/docs·/admin 404, 지급 POST 403(머리글 위조해도 403), 상담원 명단 숨김, fde-web 200 유지. `redir /console 302`가 경로 조건으로 읽혀 / 가 빈 200이던 것을 `redir * /console 302`로 고침.
- 다음 할 일: 발표 뒤 기존 인프라 이전과 gateway JWT 검토.

## 2026-12-15 (4강 숙제: 금액 구분, 멀티 에이전트 기록)
- 한 일: 조사 보고의 144,000원은 보상액이 아니라 피해 주문 금액임을 확인. `find_affected` summary가 피해 주문 금액(damaged_order_amount)과 보상액(reward_amount = 고객당 쿠폰 × 고객 수, 겹침 차액 전)을 따로 서버에서 계산하고, 조사 Agent는 둘을 이름 붙여 옮김(hermes 재실행: 144,000원 / 15,000원). README 발표 뒤 할 일에 A2A 서버 끄기 추가. 멀티 에이전트(강의 내용, 지금은 순차형 두 칸, 허브형 총괄 Agent 계획)와 외부 공개 계획을 README에 기록.
- 결정: 총괄 Agent 구현과 외부 공개(`ops.jsangho.cloud` 추천)는 사용자 결정 대기. 공개 시 Caddy 기본 인증, /console만 공개, 443 개방이 전제.
- 결정(추가): 시스템 이름 **Afterbell**(경보 뒤를 맡는다는 뜻). 화면 머리글·제목, README 제목에 반영. 하위 도메인은 `afterbell.jsangho.cloud` 추천.
- 결정(추가): 총괄 Agent와 외부 공개는 발표 뒤로. 공개 조건: 기존 인프라로 이전, gateway.jsangho.cloud JWT 로그인, 읽기 전용.
- 다음 할 일: 발표 뒤 총괄 Agent·외부 공개 다시 결정. 발표 뒤 claude 로그아웃과 A2A 서버 끄기.

## 2026-12-15 (4강 숙제: A2A 연결)
- 한 일: 3강 실습 07(A2A) 구조로 장애 조사 Agent를 A2A 서버(`a2a/investigator_server.py`, Agent Card skill "장애 조사", 안에서 ask.sh 실행)로, 배포 Agent를 A2A 클라이언트(`a2a/deploy_agent.py`)로 만들고 deploy.sh가 멈춤·되돌리기 판정일 때 부르게 함. hermes에 a2a-sdk 1.4.1(시스템 pip로 venv에 설치), 127.0.0.1:9002, 메모리 약 58MB. `test_a2a.py` 추가, 테스트 5개 모두 통과.
- 결정: 판정은 규칙이 하고 A2A 조사는 설명만(판정 불변). 모델은 강의의 OpenRouter 대신 기존 haiku. 조사 구간이 뒤 장애를 섞던 문제 → `check_deploy`에 until 추가. LLM이 금액 합계를 틀림(144,000 → 166,000) → `find_affected`에 서버 계산 summary 추가.
- 다음 할 일: 설계서 4강 절에 "에이전트끼리 A2A 구현됨(배포 Agent → 장애 조사 Agent)" 반영(챗). 커밋은 요청 시. 발표 뒤 hermes A2A 서버 끄기(`kill $(cat ~/hw_zabbix/a2a/server.pid)`)와 claude 로그아웃.

## 2026-12-15 (4강 숙제: 저녁 피크 시나리오, 겹침 정책)
- 한 일: 장애 장치를 동시·부분 피해로 바꿈(결제 비율, 가게 목록, 배차 비율, add/off). 부하 생성기 손님 400명, 결제 실패 손님 절반 재주문. `run_peak.sh`로 hermes에서 실행 → 173 배차 지연, 174 결제 오류(겹침), 177 가게 접수 오류(4곳). 화면: 종류·시간을 앞에 둔 이름, 종류별 보기, 겹친 장애 안내와 고객 배지, 차액 표시. `test_overlap.py` 추가(4개 테스트 모두 통과). 배포는 deploy.sh로 시나리오 전후 2번(모두 정상).
- 결정: 겹치는 것은 주문이 아니라 고객(결제 실패 주문은 배차까지 안 감). 정책 `overlap_policy` = max_per_customer(실제 시간대가 겹친 장애에서 고객당 가장 큰 쿠폰 하나, 받은 만큼 빼고 차액), per_incident로 바꿀 수 있음. 등급은 깎기 전 전체 대상 기준. 25·87·89·91은 목록에서만 숨김(캐시·기록 유지).
- 추가: 시연 순서 173 승인(PIN) → 174 차액(겹친 3명 1,000원, 총 57,000원) → 174 규칙 지급(T1)을 README에 적고, hermes에서 리허설과 reset_demo를 두 번 돌려 같은 결과 확인. 174는 지급 버튼 말고는 지급 경로가 없음(예약 작업 없음, MCP는 읽기만). reset_demo 백업 폴더가 같은 초에 겹치던 문제 수정. 서버 Agent도 174 = 21명으로 답함.
- 결정(추가): 발표는 일괄 지급 그대로. 고객별 선택 지급은 T2 우회 위험으로 넣지 않고, 고객별 보류는 다음 단계로 README에만 적음.
- 다음 할 일: 설계서에 겹침 정책 반영 완료(챗). 3강 제출·발표, 발표 뒤 hermes에서 claude auth logout.

## 2026-12-15 (강의 3강 숙제 주제 확정, 4강 숙제 로컬 작업)
- 한 일: 3·4강 슬라이드를 읽고 숙제 주제를 골랐다. 3강 설계서 "배달앱 주문 운영 AX"(운영 업무 Agent 5개 + 서비스 운영 Agent 3개, T1~T3 승인, MCP 7개)는 클로드챗에서 쓰고 여기서 검토했다(문서는 채팅 쪽에 있음). 4강용 `experiments/week4/hw_zabbix/`: 가짜 주문 API, order-mcp(`find_affected`), zabbix-mcp(`get_incident`, `list_problems`), 가짜 Zabbix, 샘플 기록, `check_mcp.py`, `test_local.py`(통과). 샘플에서 피해 주문 12건, 고객 10명, 장애 1001의 발생·복구 18:00:00~18:12:30을 확인했다.
- 결정: 주제는 DeskCue 대신 배달앱(대중성 + Zabbix 장애 → 보상으로 3·4강 연결). 서버 설치는 미뤘다: hermes가 2 vCPU·1.9GB라 슬라이드 사양(4 vCPU·8GB)과 다르다. 설치 조건은 메모리 상한, 설정 최소화, 전후 비교, compose down 원복.
- 추가(서버): 사용자가 Lighthouse 콘솔로 hermes가 유일한 발급 서버(서울, 2 vCPU, 2GB)임을 확인. `~/hw_zabbix`에 Docker로 PostgreSQL·Zabbix 7.0·가짜 주문 API·트래픽 생성기 설치(메모리 상한, 127.0.0.1만, 비밀값은 서버 .env 600). Zabbix 캐시 8MB에서 out of memory로 멈춰 32MB로 올림. 가용 메모리 1158→915MB, 기존 앱 200 유지. 장애 시연: 30초 장애는 안 잡힘, 3분 31초 장애는 이벤트 25(발생 10:13:10, 복구 10:14:50). 발생이 실제보다 약 2분 30초 늦어 `find_affected` 여유를 앞 3분·뒤 1분으로 바꿈(Zabbix 시각 그대로면 53건 중 16건만, ±5분이면 짧은 장애 8건 섞임, 바꾼 뒤 53건·38명 정확). 컨테이너 안 check_mcp로 실제 Zabbix 확인.
- 추가(역산): 고정 보정은 이번 장애에 맞춘 값이라, zabbix-mcp에 `get_outage_window`(실패율 이력에서 이벤트를 품은 '실패율 > 0' 연속 구간, 시작은 수집 주기 10초 앞당김, 이력 없으면 고정 보정)와 `get_fail_rate_history`를 추가하고 `find_affected` 여유 기본값을 0으로 바꿨다. 이벤트 25: 10:10:40~10:15:10 → 53건·38명. 기준을 '> 0.5'로 하면 1분 평균 때문에 첫 30초 실패가 빠져서 '> 0'으로 정했다.
- Hermes Agent 확인(키 값은 안 봄): 모델 anthropic/claude-opus-4.6, base_url OpenRouter, 그런데 OpenRouter 등 LLM 키가 어디에도 없다. MCP 항목도 없다. 스킬은 기본 묶음만 있고 12-12 이후 새로 저장된 것 없음.
- 추가(서버 안 Agent): 사용자 결정으로 hermes에 Claude Code 2.1.347 설치, 사용자가 구독 로그인. `agent/ask.sh`: `--tools ""`(내장 도구 끔), `--strict-mcp-config`, 조회 도구 7개만 허용, haiku. 질문 3개 모두 정답(열린 장애 없음, 장애 25 실제 10:10:40~10:15:10, 보상 53건·38명). 실행 중 가용 메모리 최소 833MB, 기존 앱 200. Hermes Agent는 키가 없어 손대지 않음.
- 추가(화면): 운영자 콘솔 `/console`(`console_api.py`, `console.html`, `policy.json`, `test_console.py` 통과). 결제 실패율 타임라인에 실제 피해·Zabbix 구간·짧은 끊김을 겹쳐 보이고, 보상안 한 문장, 대상 고객 표, 지급(서버가 등급 재계산, 중복 키, T2 승인자, T3 거부). 질문창은 사용자 결정으로 뺌. 헤드리스 Chromium으로 데스크톱·모바일 확인(모바일은 그래프만 가로 스크롤). 장애 25는 53건·38명·114,000원·T2, 지급 안 함.
- 추가(화면 개편): 사용자 의견(무슨 시스템인지, 뭘 하라는지 모르겠음)으로 '장애 보상 센터'로 바꿈. 첫 화면에 목적과 업무 4단계, 장애 화면에 지금 할 일·단계 진행·단계별 섹션·고객 알림 미리보기. 정책에 쿠폰 유효기간 7일 추가. 테스트 통과, 데스크톱·모바일·hermes 캡처 확인.
- 추가(사유·이름): 장애 사유 3가지(결제 오류, 가게 접수 오류, 배차 지연)를 주문 API·Zabbix(항목 6, 트리거 5)·MCP에 넣음. 고객·가게·메뉴는 가상 이름으로 표시. 서버에서 가게 접수·배차 장애를 실제로 내서 이벤트 89, 91 확보(87은 재시작으로 끊긴 시도라 숨김).
- 추가(콘솔 개편): 클로드챗 캔버스 추천안 "결정 우선"으로 화면을 새로 만듦. 검토 뒤 결정: 결재 라인은 실제 주체만(서버 규칙, 정책 파일, 상담원), 질문창·고객 제외·신고 환불은 빼고, T2 승인은 상담원 명단+PIN(로그인은 설계서에만), 되돌리기 대신 승인 뒤 5분 발송 대기, 같은 주문은 어느 장애에서든 한 번만 보상, 고정 보정이 이웃 장애와 겹치면 잘라냄. 테스트 통과, 로컬·hermes(PC·모바일) 캡처 확인.
- 추가(완성도): (1) 서버 Agent를 새 MCP로 다시 확인, 질문 3개 모두 화면 값과 같음. (2) `reset_demo.py`(지급 기록만 백업 폴더로). (3) 배포 Agent ↔ Zabbix: `deploy.sh` + `deploy_guard.py`(배포 전 확인, 유지보수, 배포 뒤 감시, 되돌리기 권고), MCP 도구 `check_deploy`. hermes에서 통과·멈춤·되돌리기 권고 세 경우 확인. (4) Zabbix 대시보드 "배달 장애 보상"과 경보의 보상 화면 링크. 테스트 3개 통과. 남은 한계: 기록이 쌓이면 장애 목록이 느려짐(1.2만 줄에 1.5초).
- 추가(캐시): 끝난 장애 결과를 한 번만 계산해 `plan_cache/`에 저장(복구 5분 뒤, 고정 보정은 30분 뒤). 지급 상태는 따로 매번 읽음. 저장 전 계산은 장애 시간대 근처 기록만 읽음. 부하 생성기는 계속 켜 둠(클로드챗 의견 반영). hermes에서 장애 목록 1.48초 → 0.08초.
- 다음 할 일: 3강 설계서 제출과 발표. 끝나면 hermes에서 claude auth logout.

## 2026-12-12 (강의 4강 실습 03: 메모리, experiments/week4)
- 한 일: 오늘 실습을 `experiments/week4/`로 모았다(README에 실습 02 위치 안내, 실습 02 파일은 Actions 때문에 저장소 루트에 둠). `lab03_memory/`: create_agent + SqliteSaver(단기) + SqliteStore·로컬 임베딩 e5-small(장기) + SummarizationMiddleware + NOTES.md Scratchpad. API 키가 없어 `headless_llm.py`로 `claude -p --model haiku`(구독)를 LangChain 모델로 감쌌다. `vector_pitfall.py`(API 없음)로 유사도 순서 함정 재현. `demo.py --fresh` 7/8 통과(`demo_run.log`).
- 결정: 기본 모델은 헤드리스(LAB03_LLM=api면 .env 키). 실패 1건은 Scratchpad: t1에서 주의(재시작 금지)를 NOTES.md에 적지 않았고, t4에서 NOTES.md를 통째로 새로 쓰며 주의 칸이 다른 내용으로 바뀌었다.
- 추가: Scratchpad 보강(`add_caution` 도구, `write_notes`는 기존 주의 항목이 빠지면 저장 거부, 프롬프트 규칙). 재실행 8/9(`demo_run.log`): Scratchpad 3개 통과, t3는 NOTES.md 주의를 이유로 거절. 실패 1건은 요약 미발생(대화 약 371토큰 < 기준 600, 답이 짧았음). 요약 기준을 메시지 수(8개 초과, 4개 유지)로 바꾸고 5단계만 다시 돌려 2/2(`demo_run_summary.log`).
- 다음 할 일: 없음(실습 03 끝). 필요하면 전체 `demo.py --fresh` 한 번 더.

## 2026-12-12 (강의 4강 실습 02: GitHub Actions 배포)
- 한 일: hermes 서버(Tencent Lighthouse, `ssh hermes`)에 GitHub Actions 배포를 붙였다. 배포 전용 키 `~/.ssh/github_actions_deploy`를 서버에 등록하고 Secrets(SSH_HOST, SSH_USER, SSH_PRIVATE_KEY)를 넣었다. 서버에 Docker·compose를 설치하고 ubuntu를 docker 그룹에 넣었다. Caddy는 :80 → 127.0.0.1:8080 프록시로 바꿨다(백업 `/etc/caddy/Caddyfile.bak-20261212`). 방화벽 80·443을 열었다. PR #1로 `.github/workflows/deploy.yml`과 `deploy/`(확인용 앱)를 master에 merge했고, 첫 배포 성공과 `/health` 응답을 확인했다.
- 결정: 배포 대상은 행사 서비스가 아니라 확인용 앱(API 키를 서버에 두지 않고 공개 비용 위험을 피하려고, 사용자 선택). 배포 트리거는 master push와 수동 실행.
- 다음 할 일: 필요하면 도메인과 HTTPS(Cloudflare A 레코드, Caddy 사이트 블록). 행사 서비스 배포는 API 키 관리와 공개 범위를 정한 뒤.
- 추가(같은 날): PR #2로 `deploy/ops.sh`(status, domain, folder, host)를 만들었다. 서버 폴더는 저장소 변수 `DEPLOY_DIR`로 지정하고, compose 프로젝트 이름을 `fde`로 고정했다. 서버 컨테이너는 미리 fde 프로젝트로 옮겼다. `folder`는 PR merge 뒤에 시험한다.

## 2026-12-03 (RAG 모델 변경 허용: CLAUDE.md 예외 추가)
- 한 일: `CLAUDE.md`의 모델 규칙에 예외를 추가했다. `experiments/week2/RAG_work/`의 RAG 실험은 새 키 조건 없이 환경변수 `CLAUDE_MODEL_RAG`로 모델을 지정할 수 있다. `eval_mmarco/llm/llm_hdr_pool40.py`의 MODEL을 이 환경변수로 읽도록 바꿨다(기본 `claude-haiku-5-5`, 확인 완료). 이 변수는 후보 채점·순위 단계(posmerge, pointwise, top5rank)에 적용된다. 재작성 검색문 생성(`rewrite/`)은 아직 haiku 고정이다.
- 결정: 사용자 지시로 새 키 조건을 RAG 폴더에 한해 뺐다. `.env`는 바꾸지 않는다. 다른 폴더는 기존 규칙을 따른다. 모델을 바꾼 실험은 `RUN_LOG.md`에 모델 이름과 함께 기록한다.
- 다음 할 일: 모델을 바꿔 현재 최고 파이프라인을 216·126문항에 돌릴지 정한다(사용자 확인 필요, 호출 비용 발생).

## 2026-11-28 (36~45쪽 V2 시도 삭제)
- 한 일: 사용자 요청으로 36~45쪽 인덱스 V2 두 번의 시도를 지웠다. 로컬: `eval_v2/run1/`, `eval_v2/eval_results_v2.json`, `eval_v2/eval_report_v2.html`, `eval_v2/artifact/eval_report_v2.html`. 아티팩트 https://claude.ai/artifact/5SogYUVPeAzwUUgUHTsPwg(버전 1·2)는 삭제 확인이 세션에서 불가해 지우지 못했다. 사용자가 `/artifacts`에서 직접 삭제해야 한다.
- 남긴 것: 100쪽 인덱스 결과(`eval_results_v2_100p.json`, `eval_report_v2_100p.html`, 아티팩트 DMTFmHPL1KZvhSc7EhRgFV), 질문 세트(`eval_set_v2.json`), 100쪽 청크와 인덱스(`chunks.jsonl`, `chroma_db`).

## 2026-11-28 (대회 Baseline 제출 파일)
- 한 일: 대회 사이트(rag-contest.asmr-cove.workers.dev)에서 `policy.pdf`(294쪽)와 `submission_template.json`(질문 250개)을 `experiments/week2/RAG/contest/data/`에 받았다. `baseline.py`: pymupdf4llm(`use_ocr=False`), 쪽 번호를 유지한 전체 텍스트를 RecursiveCharacterTextSplitter 500자·100자 겹침으로 나눠 676개 청크, multilingual-e5-small, Chroma(`db/`) 코사인, 질문마다 Top-5 원문을 contexts에 넣어 `submission.json`(1.23MB)을 만들었다. `check_submission.py`로 형식 검사를 통과했다(id q001~q250 고유, contexts 5개 이하, passage 500자 이하, 3MB 이하). `make_submit_check.py`로 `submit_check.html`(질문별 Top-5, 쪽 번호, 원문)을 만들었다.
- 결정: 첫 실행은 pymupdf4llm이 OCR(RapidOCR)을 자동으로 돌렸다. 요구는 OCR 끔이므로 `use_ocr=False`로 고쳐 다시 만들었다. 제출은 올리지 않았다(업로드·채점은 사용자가 한다). 점수는 로컬에서 확인할 수 없다(정답 위치 비공개).
- 다음 할 일: 사이트에 `submission.json`을 올려 MRR@5를 확인한다. 점수가 낮으면 청크 크기와 리랭커를 비교한다.

## 2026-11-28 (v2 100쪽 인덱스)
- 한 일: 질문은 랜덤 100쪽에서 나왔으므로 답도 그 100쪽에서 찾아야 한다는 지적을 받아, 같은 100쪽으로 RAG 인덱스를 만들었다. `eval_v2/build_index_v2.py`가 베이스라인 방식(조 단위 분할 + 200자·40자 겹침, multilingual-e5-small, Chroma 코사인)으로 615개 청크를 만들었다. `search.py`에 `RAG_DIR` 환경변수를 추가했다(없으면 기존 36~45쪽 인덱스 그대로).
- 결과(100쪽 인덱스): Recall@5 0.80, MRR 0.64. 근거 충실도 평균 1.97(2점 31, 1점 1). 정책 내 질문인데 보류 5개. 오류 3개(v2-05, v2-24, v2-29: 답변 출력이 max_tokens 2000 한도에 걸림, 채점 전 단계에서 기록).
- 이전 36~45쪽 인덱스 결과(Recall 0.025)는 이 질문 세트에 맞지 않는 비교였다. 같은 질문 세트를 100쪽 인덱스로 다시 잰 값이 이 결과다.
- 아티팩트: https://claude.ai/artifact/DMTFmHPL1KZvhSc7EhRgFV (새 링크)
- 다음 할 일: 답변기의 max_tokens 2000 한도 오류(3건)를 정할지 정한다(베이스라인 변경). 빗나간 8문항(정답 쪽이 Top-5 밖)의 원인을 본다.

## 2026-11-28 (평가 v2 재실행, 시드 2028)
- 한 일: 같은 지시로 V2를 다시 만들었다. `eval_v2/`에서 시드 2028로 policy.pdf 100쪽을 뽑고(`sample_pages.py`), 기존 Docling으로 파싱했다(`parse_sample.py`, 97쪽에 청크, 빈 쪽 3개). 리프 섹션 청크 272개(40자 미만 제외) 중 시드 2028로 40개를 뽑았다(`build_eval_chunks.py`). 40개 청크에 haiku로 질문을 만들었고(`gen_questions.py`), 이번에는 청크를 교체하지 않았다. 질문이 비는 항목이 나와 "항상 한 문장"을 규칙에 넣고 같은 40개를 다시 생성했다. 이전 실행은 `eval_v2/run1/`에 보관했다.
- 평가: RAG는 기존 베이스라인(인덱스 67개, 36~45쪽). 결과: Recall@5 0.025(40문항 중 1개, v2-33 p.37, 1위), MRR 0.025, 근거 충실도 7개 모두 2점, 정책 내인데 보류 32개, 응답 오류 1개(v2-02, max_tokens). 정답이 36~45쪽에 있는 문항은 1개뿐이라 이 설정의 최댓값도 1/40이다.
- 결정: 응답 오류는 답변기를 바꾸지 않고 그 문항만 '오류'로 기록하고 평가를 계속하게 했다(`eval_answer.py`). 리포트 렌더링에서 오류 행과 JSON 문자열 키를 처리하도록 고쳤다.
- 아티팩트: 같은 파일 경로로 다시 발행해 기존 링크(https://claude.ai/artifact/5SogYUVPeAzwUUgUHTsPwg)의 Version 2가 되었다. 이전 버전(Version 1)은 버전 기록에 남는다. 새 URL이 필요하면 따로 발행해야 한다.
- 다음 할 일: RAG 인덱스 범위를 정한 뒤 재평가한다(평가 청크를 넣은 참고 실험 여부 결정 필요). 질문 중 목차·요약서·이미지 관련 문항(v2-08, v2-12, v2-15, v2-25)은 약한 질문으로 표시해 둔다.

## 2026-11-28 (랜덤 100쪽 기반 평가 v2)
- 한 일: 기존 평가 문항이 쉬워서 새 평가 세트를 만들었다. `experiments/week2/RAG/eval_v2/`에 (1) policy.pdf 294쪽에서 시드 2026으로 100쪽을 뽑고(`sample_pages.py`), (2) 기존 파서와 같은 Docling(CPU, OCR 끔)으로 파싱했고(`parse_sample.py`), (3) 리프 섹션 단위로 자른 청크 238개를 만들었다(`build_eval_chunks.py`, 40자 미만 제외). 이 청크는 평가 문제 생성용이며 RAG 인덱스에는 쓰지 않았다. (4) 청크 40개를 시드 고정으로 뽑아 claude-haiku-5-5로 고객 말투의 질문을 만들었다(`gen_questions.py`). 조항이 내용 없음·생성 실패이면 미사용 청크로 교체했다(10개 교체). 결과는 `eval_set_v2.json`.
- 평가: RAG는 기존 베이스라인 그대로(인덱스 67개 청크, 36~45쪽, `search/`의 retrieve 와 answer). `eval_answer.py`에 `--set --results --report` 인자를 추가했다. 결과: Recall@5 0.025(40문항 중 1개), MRR 0.013, 답변 6개 근거 충실도 전부 2점, 보류 34개(정책 내 질문인데 보류). 정답 쪽이 36~45쪽에 있는 문항은 1개(v2-23)뿐이었고 그것만 검색됐다(2위).
- 결정: 낮은 Recall의 원인은 답변기가 아니라 인덱스 범위다(정답 대부분이 인덱스 밖). 인덱스를 넓힐지는 사용자가 정한다. 근거 충실도 2점은 '제공된 발췌에 근거함'이고 '정답을 맞힘'이 아니다. v2-02, v2-30은 정답 쪽 대신 41~42쪽 근접 조항으로 답했다. 정답 기준 채점은 아직 없다.
- 아티팩트: `https://claude.ai/artifact/5SogYUVPeAzwUUgUHTsPwg` (비공개). 페이지의 <title>이 제목으로 쓰였다.
- 다음 할 일: 인덱스를 100쪽 또는 294쪽으로 넓힐지 정한다. 정답 쪽 기준 판정(정답 청크 대비 맞힘 여부)을 추가한다. 질문 중 법령 개정 조항 문항이 4개로 중복되어 있으니 줄인다.

## 2026-11-28 (답변기 평가와 수정)
- 한 일: `experiments/week2/RAG/search/eval_set.json`을 만들었다. 질문 10개 중 정책 내 8개의 정답 쪽을 policy.pdf 텍스트에서 직접 확인했다(p.37~44, 정답은 모두 인덱스 범위 36~45 안). 정책 외 2개는 정답 없음. `eval_answer.py`로 검색 Recall@5·MRR, 채점 LLM(claude-haiku-5-5)의 근거 충실도 0·1·2점, 정책 외 보류 정확도를 계산해 `eval_report.html`을 만들었다. 평가 결과는 `eval_results.json`.
- 결과(수정 후): Recall@5 1.00, MRR 1.00(정책 내 8개 모두 정답 쪽이 1위), 근거 충실도 평균 2.00(8개 모두 2점), 정책 외 보류 2/2. 채점 판정이 너그럽지 않은지 확인하려고 틀린 답(크라운치료를 임플란트 수술로 설명)을 넣었더니 0점이었다.
- 발견과 수정: (1) quote 검사가 PDF 띄어쓰기('의 료급여')와 엔티티(&lt; → <) 차이로 q05 인용 1건을 가짜 실패로 판정했다. quote 비교를 엔티티 해제와 공백 제거 후 비교로 고쳤다. (2) 보류 기준을 더했다: 본문에 실제로 있는 quote가 하나도 없으면 답하지 않고 보류한다. 이번 평가에서는 발동하지 않았다. 수정 전 결과는 `eval_results_before_fix.json`, `eval_report_before_fix.html`에 남겼다. 수정 전후 인용 수(16→13)는 q05 실패 인용을 버린 것과 모델 출력의 변동이 섞여 있다.
- 바로잡은 것: eval_set의 q07 근거 조항을 제3조에서 제4조 ②로 고쳤다(재해 기간 문장은 제4조 청크에 있음). 답변기가 '제4조 제2항'이라 한 것이 맞았다.
- 한계: 질문 10개뿐이고 정책 내 질문은 모두 직접 찾는 질문이라 점수가 천장에 붙었다. 채점은 답변기와 같은 모델이 한다. 정책 외 보류는 점수 하한 -3에 기대고 있다. q09 1위 청크 점수는 -3.498로 여유가 0.5뿐이다. 인덱스는 294쪽 PDF 중 36~45쪽만 담고 있다. 정답 쪽은 모두 그 안에 있지만, 같은 문구가 p.91, p.124 등 다른 특약 구간에도 있어 그 구간 질문은 검색되지 않는다.
- 다음 할 일: 정책 외 질문과 어려운 정책 내 질문(여러 조항에 걸친 질문)을 늘린다. 점수 하한 -3이 충분한 여유를 주는지 더 많은 정책 외 질문으로 확인한다. 인덱스 범위(36~45쪽) 밖 특약을 넣을지 정한다.

## 2026-11-28 (약관 근거 답변기)
- 한 일: `experiments/week2/RAG/search/answer.py`에 `answer(question)`을 만들었다. `retrieve(query, 5)`로 찾은 청크 중 리랭커 점수 -3 미만을 뺀 뒤, 남은 청크를 [1]~[5]와 'p.쪽 조항'을 붙여 claude-haiku-5-5에 넘긴다. 출력은 `output_config.format`(JSON 스키마)으로 받는다(answer, citations: n·quote). 쪽과 조항은 모델이 아니라 청크 메타데이터에서 채우고, quote가 청크 본문에 있는지 코드로 검사한다(공백 정규화 후 부분 문자열). 남은 청크가 없으면 모델을 부르지 않고 '약관에서 찾을 수 없습니다.'와 빈 citations로 보류한다. 시스템 프롬프트는 RULES 5가지다. `answer_review.py`로 `answer_review.html`을 만들었다.
- 검증: test_questions.json 10개 실행. 약관 질문 8개는 답했고, 정책 외 q09·q10은 점수 필터로 청크가 모두 빠져 보류됐다. quote 검사는 통과 9, 실패 3이다. 실패는 q05(모델이 '보험기간'을 '험기간'으로 줄이고, 청크의 '&lt;별첨1&gt;'을 '<별첨1>'로 적음)와 q06 인용 2개(원인은 아직 확인 안 함)다. 검사는 엄격하게 두었고 실패를 숨기지 않았다.
- 결정: API 키는 환경변수 ANTHROPIC_API_KEY를 먼저 보고, 없으면 .env의 CLAUDE_API_KEY를 읽는다(CLAUDE.md 규칙). 모델은 haiku로 고정했다. 반환에 보류 여부(held)와 버린 인용 수(dropped)를 추가했다.
- 다음 할 일: quote 실패 원인(공백·문자 변형)을 확인하고, 검사 방식(공백 무시 여부)을 정한다. 실패는 모델 출력 문제이므로 프롬프트에 '글자 그대로 복사'를 강화할지도 본다.

## 2026-11-28 (리랭커 추가와 세 전략 비교)
- 한 일: `experiments/week2/RAG/search/search.py`의 `hybrid_search(query, k, rerank=False)`에 리랭커를 더했다. BM25 Top-20과 Vector Top-20을 RRF(k=60)로 합친 후보 20개를 `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`(CPU)로 다시 채점해 Top-k를 고른다. `retrieve(query, k=5)`는 이것을 감싼 최종 검색으로, 반환은 chunk_id·page·clause·text·score(리랭커 점수)다. `compare_rerank.py`로 `rerank_compare.html`을 만들었다(Vector / Hybrid / Hybrid+Rerank 질문당 평균 시간, 질문마다 Top-5 나란히와 순위 변화 ↑↓·NEW, 리랭커 1위 점수 막대그래프).
- 검증: 질문 10개를 세 전략으로 검색해 HTML을 생성했다. 시간은 세 전략을 모든 질문에 한 번씩 미리 돌린 뒤 쟀다(모델 로딩 제외). 처음에는 첫 실행 비용이 Vector 쪽에 몰려 Vector 0.154s, Hybrid 0.020s로 나왔으므로 순서를 바로잡았다. 현재 평균: Vector 0.016s, Hybrid 0.016s, Hybrid+Rerank 0.643s. 리랭커 1위 점수는 약관 질문 q01~q08이 2.1~8.6, 약관 밖 q09·q10이 -3.5, -6.3으로 나뉜다. q04(2.146)와 q07(2.622)은 약관 질문인데도 낮아서, 점수만으로 임계값을 정하면 약관 질문을 놓칠 수 있다.
- 결정: 리랭커 점수는 Hybrid의 RRF 점수와 직접 비교하지 않는다(화면 설명에 명시). 리랭커는 LLM이 아니므로 CLAUDE.md의 haiku 제한 대상이 아니다.
- 다음 할 일: 브라우저에서 rerank_compare.html 확인. 리랭커 점수 임계값으로 약관 밖 질문을 거를지 정한다.

## 2026-11-28 (Chroma 벡터 DB와 검색 데모)
- 한 일: `experiments/week2/RAG/search/`에 `build_db.py`(chunks.jsonl 67개를 multilingual-e5-small로 임베딩해 `chroma_db`의 컬렉션 policy에 저장, 코사인 거리, 메타데이터 page·section·clause, 문서 'passage: ', 384차원), `test_questions.json`(10개: 약관 답 8개, 약관 밖 2개 q09·q10), `search.py`(vector_search(query, k) → chunk_id·page·clause·text·score, score = 1 - 거리), `server.py`(표준 라이브러리, 기본 포트 8765), `search_demo.html`(검색창, Top-k, threshold 슬라이더, 질문 버튼, 결과 흐림·결과 없음, 오른쪽 청크 전체 탭)을 만들었다.
- 검증: DB 67개 저장 확인. 질문 10개를 검색했을 때 모두 최고 순위가 해당 쪽·조항에 맞았다. 서버 엔드포인트(/, /api/search, /api/questions, /api/chunks, 잘못된 k는 400)를 응답 확인했다. 검색 화면의 자바스크립트 동작은 브라우저로 보지 않았다.
- 결정: 기본 포트는 8765. 8000번은 다른 서비스(uvicorn main:app)가 쓰고 있어 건드리지 않았다. 임베딩과 검색은 CPU에서 실행하고 LLM은 쓰지 않았다.
- 발견: 약관 밖 질문(q09 0.881, q10 0.828)의 최고 유사도가 약관 질문(0.87~0.91)과 겹친다. 임계값 하나로 약관 밖 질문을 걸러내기 어렵다.
- 다음 할 일: 브라우저에서 검색 화면 동작 확인. 임계값으로 약관 밖 질문을 거를 방법(예: 임계값 재조정, 다른 임베딩 비교)을 정한다.

## 2026-11-28 (policy.pdf 36~45쪽 청킹 비교)
- 한 일: `experiments/week2/RAG/chunking/`에 36~45쪽을 Docling(CPU, OCR 끔)으로 파싱해 `md/p036.md`~`p045.md`로 저장했다. p038을 고정 길이(200자·40자 겹침), 재귀 분할(RecursiveCharacterTextSplitter 200자·40자 겹침), 문서 구조(줄 맨 앞 제n조)로 나눴다. 메타데이터(page, section, clause, 글자 수)는 LLM 없이 정규식과 PDF 목차로 붙였다. 결과는 `chunk_compare.html`. 36~45쪽 전체를 조 단위로 나눈 뒤 조 안을 200자·40자로 잘라 `chunks.jsonl`(67개, 조 11개)을 만들었다.
- 결정: section은 PDF 목차의 '제n관' 쪽 범위로 정했다(36~39쪽 제1관, 40~45쪽 제2관). clause는 줄 맨 앞 '제n조'와 그 줄의 제목을 쓴다. 조가 나오기 전의 글(36쪽 맨 앞 2개 청크)은 clause를 빈 값으로 둔다. langchain-text-splitters를 venv에 설치했다.
- 발견: Docling 출력에 "&lt;별첨1&gt;"처럼 HTML 이스케이프가 남는다. 청크 텍스트에 그대로 들어가므로 검색 전에 정리가 필요할 수 있다.
- 다음 할 일: chunk_compare.html을 브라우저로 확인하고, 방식별 검색 품질을 비교할지 정한다.

## 2026-11-28 (PDF 파서 3종 비교 화면 만듦)
- 한 일: `experiments/week2/RAG/pdf_parser_compare/`에 `pdf_parser_compare.py`와 결과 `pdf_parser_compare.html`을 만들었다. policy.pdf(보험 약관)에서 seed 42로 10쪽을 뽑았다(38·78쪽 포함, 선택: 13, 38, 54, 59, 73, 78, 117, 128, 143, 282). pymupdf4llm, Docling, MarkItDown으로 쪽마다 Markdown을 만들고 시간과 글자 수를 쟀다.
- 결정: CPU만 쓰고 OCR은 껐다(Docling do_ocr=False, pymupdf4llm use_ocr=False). Docling 모델 로딩은 측정에서 뺐다. 파일은 `data/policy.pdf`에 두었다.
- 설치: venv에 pymupdf4llm, pymupdf, markitdown[pdf], CPU torch, docling 설치. MarkItDown은 [pdf] 추가 설치가 필요했다.
- 발견: policy.pdf 주소가 `rag-contest.asmr-cove.workers.dev`로 바뀌었다(이전 주소는 DNS 조회 실패). `file` 명령은 256쪽, pymupdf는 294쪽으로 센다.
- 다음 할 일: 브라우저에서 HTML 확인, 쪽수 차이(256과 294) 원인 확인.

## 2026-11-28 (experiments를 주차별로 나누고 폴더 이름에서 W1, W2를 뺌)
- 한 일: `experiments/week1/`(llm, llm_work, llm_assignment)과 `experiments/week2/`(RAG)로 나눴다. 이름은 `llm_W1` → `week1/llm`, `llm_W1_work` → `week1/llm_work`, `llm_W1_assignment` → `week1/llm_assignment`, `RAG_W2` → `week2/RAG`. 경로 문자열 46개 파일(코드, README, CLAUDE.md, SPEC, STATE, .gitignore)을 고쳤다.
- 고친 것: 프로젝트 루트를 상위 폴더 개수로 찾는 코드 18곳(`parents[2]`→`[3]`, common/llm.py `[3]`→`[4]`, 평가 래퍼와 gen 스크립트의 `.parent` 개수)을 한 단계 늘렸다. 패키지 import `from llm_W1_work.…`는 `from llm_work.…`로, judge_score_sonnet의 sys.path는 `experiments/week1`로 바꿨다.
- 결정: 이 기록(HISTORY)의 과거 항목은 당시 경로 그대로 두었다. 이름 규칙은 week1/week2 아래에서 `llm`, `llm_work`, `llm_assignment`, `RAG`로 했다.
- 검증: 테스트 34개 파일 통과(종료 코드 0). `experiments/`와 `backend/eval/` 파이썬 파일 컴파일 통과. 각 루트 계산이 `.env`가 있는 `/home/sangho/fde`를 가리키는지 확인. 평가 스크립트는 API 호출이 필요해 실행하지 않았다.
- 다음 할 일: 평가 스크립트 한 건을 `--limit 1`로 실제 실행해 확인(haiku 사용). `backend/data/sessions.json`에 어제 기록된 세션 항목 1개가 남아 있어 `{}`로 비울지 결정.

## 2026-11-27 (서비스 이름을 "행사 콜 데스크"에서 "데스큐"로 바꿈)
- 한 일: 화면 상단바, 탭 제목, 메인 제목을 "데스큐"로 바꿨다(`frontend/app/` 13곳, `backend/CLAUDE.md` 1곳). `npm run build` 통과. legacy-html은 참고용이라 그대로 두었다.
- 결정: 한글 표기 "데스큐", 영문 표기 "DeskCue". 홈페이지 주소는 `deskcue.jsangho.cloud`. 상표와 도메인 확인은 사용자가 맡았다. 코드 패키지 이름 `apps/event_desk`는 바꾸지 않았다(내부 이름). 주소 연결(DNS)과 배포는 아직 하지 않았다.
- 추가: 화면 좌상단 표기를 "DeskCue 데스큐"로 바꾸고 Cue와 큐를 강조색(#5EEAD4)으로 칠했다. `frontend/components/BrandMark.tsx`에 모아 모든 화면이 쓴다. 브라우저 탭 제목도 "DeskCue 데스큐". 빌드 통과.
- 배포: Cloudflare Tunnel `deskcue`(ID ada5d559-…)로 `https://deskcue.jsangho.cloud`를 열었다. 설정은 `~/.cloudflared/config.yml`(8001로 전달). 사용자 서비스 2개를 등록했다: `deskcue-web`(uvicorn 127.0.0.1:8001), `deskcue-tunnel`(cloudflared). 시스템 서비스가 아니라 sudo 없이 `systemctl --user`로 관리하고, `loginctl enable-linger`로 로그아웃 뒤에도 돈다. 로컬 200, 공개 200 확인.
- 로컬 끄기: `deskcue-web`을 정지하고 자동 시작을 껐다. 터널 `deskcue-tunnel`은 계속 켜 두었다. 지금 공개 주소는 502(백엔드 없음)다. 백엔드를 다시 켜려면 `systemctl --user enable --now deskcue-web`. 이후 다시 켜서 로컬 200, 공개 200을 확인했다.
- 다음 할 일: 상표 검색(KIPRIS), 브라우저에서 로고 색 확인, 운영자 비밀번호 설정 여부 확인.

## 2026-11-27 (백엔드를 앱 하나 구조로 옮김: apps/event_desk + core)
- 한 일: 백엔드 파일 107개를 `apps/event_desk/`(domain/entities, app/use_cases/interactor, app/ports/outbound/repository.py, adapters/inbound/api/v1·schemas, adapters/outbound/repositories, dependencies/providers.py)와 `core/`(app.py, 화면 라우터)로 옮겼다. ports.py와 container.py는 한 파일씩 `repository.py`와 `providers.py`로 합쳤다. 라우터의 pydantic 모델은 `api/schemas/`로 분리했다. 테스트는 `backend/tests/`에 그대로 두고 경로를 고쳤다. `backend/CLAUDE.md`를 만들고 루트 CLAUDE.md의 구조 설명과 실행 명령(`core.app:app`)을 고쳤다.
- 결정: 앱 이름은 `event_desk`. 포트와 유스케이스는 파일 위치만 옮기고 내용은 나누지 않았다. grpc, websocket, orm, pg, mappers, dto, value_objects, alembic은 자리표시 파일만 둔다. eval, scripts, data, logs는 그대로 두었다(데이터 경로가 얽혀 있다). git 저장소는 사용자 요청으로 만들지 않았다. 백업 없이 진행했다.
- 발견하고 고친 것: (1) 계층 검사 테스트가 옛 폴더 이름을 찾지 못해 조용히 통과하고 있었다. 새 위치를 보게 하고 폴더가 없으면 실패하게 했다. (2) 보안 테스트가 `app.routes`를 순회해서 검사 대상이 0개였다. OpenAPI 경로로 바꾸고 최소 50개를 요구하게 했다. 이 때 `GET /api/evaluation/report`가 로그인 없이 200을 주는 것을 찾았다. 운영 인증을 붙이고 평가표 화면이 토큰을 보내게 고쳤다.
- 검증: 테스트 34개 파일 종료 코드 0, `data/sessions.json`은 `{}`. 라우트는 옛 소스의 데코레이터와 비교해 API 경로가 모두 같다(차이는 옛 HTML 페이지 라우트와 평가표 경로뿐, 둘 다 앞선 작업의 의도된 변경). 서버를 `core.app:app`으로 다시 띄웠고 `/`, `/event/`, `/my`, `/event/evaluation/`은 200, 로그인 없는 `/api/me`와 `/api/evaluation/report`는 401.
- 다음 할 일: 브라우저 점검, 빈 자리 채우기(코드가 생길 때), 요청 기록과 legacy-html 정리.

## 2026-11-27 (화면을 Next.js 정적 내보내기로 옮김)
- 한 일: 기존 HTML 화면 13개(home, my, event, analysis, resources, schedule, tasks, dashboard, invoice, contract, customers, approvals, evaluation)를 frontend/app의 React 페이지로 옮겼다. 공통 코드는 lib/(api, session, format, query), components/(OperatorRail, Msg)에 있다. 옛 HTML은 frontend/legacy-html/에 참고용으로 남겼다. routers/pages.py는 frontend/out을 서빙하고(/x → out/x/index.html, /my/... → 손님 화면), 그 전의 /static 마운트(frontend 폴더 전체 노출)는 없앴다. no-cache는 /api 밖의 모든 경로에 건다.
- 검증: npm run build 통과(타입 검사 포함, 정적 페이지 생성). 테스트 34개 파일 종료 코드 0. 서버 경로 확인: / , /event/, /event/analysis/?id=1, /my, /my/xyz 200, 없는 경로와 /api 없는 경로 404, /event/calendar는 일정 화면으로 307. 브라우저로 누르는 점검은 아직 안 했다.
- 결정: 화면 주소는 끝에 /를 붙인다(trailingSlash). 테스트의 홈 링크 기대값을 href="/my/", href="/event/"로 고쳤다(화면 동작은 같다). 루트 data/ 폴더는 이번에 옮기지 않았다.
- 다음 할 일: 브라우저 점검(13개 화면), legacy-html 삭제 여부, 요청 기록 정리 여부.

## 2026-11-27 (실험 폴더를 experiments/로 이동)
- 한 일: llm_W1, llm_W1_work, llm_W1_assignment를 experiments/ 아래로 옮겼다. 실험 폴더 안의 프로젝트 루트 계산(.env 위치, 평가 세트 경로, 판정 스크립트)과 백엔드의 평가 보고서 경로, 평가 래퍼의 실험 폴더 경로를 고쳤다. 설명 문서의 경로도 맞췄다.
- 검증: 테스트 34개 파일 통과. 평가 화면 응답 200. 모든 파이썬 파일 컴파일 통과. 루트 .env 경로 계산 확인.
- 결정: venv/는 실행 환경이라 루트에 그대로 둔다.

## 2026-11-27 (백엔드·프론트엔드 폴더 분리와 클린 헥사고날 마무리)
- 한 일: 백엔드 전체를 backend/로 옮기고 계층별 폴더로 정리했다(adapters/llm, scripts). 화면은 frontend/에 둔다. 행사 분석 흐름(분류, 추출, 조회, 도구 호출 루프, 조건 검사, 채점, 기록)을 application/event_analysis.py로 옮기고, 규칙은 domain/, 모델 호출은 adapters/llm/gateway.py로 분리했다. 화면 라우트는 routers/pages.py로 옮겼다. app.py는 491줄(연결과 공통 함수만 남음).
- 검증: 테스트 34개 파일 종료 코드 0. 가짜 모델로 돌린 행사 흐름 시나리오에서 모델 호출 25회가 같고 응답이 같다(시각, ID, IT 세션 키 제외). 라우트 75개 일치. domain과 application의 계층 규칙 위반 없음.
- 발견: test_customer_security가 실제 모델을 호출하고 있었다(행사 흐름을 가짜로 바꾸지 않음). 테스트를 고쳤다. 그 전에 실행한 결과로 backend/logs/requests.jsonl에 test_sec_a 행 136개가 남아 있다. 정리(삭제)는 권한 거부되어 하지 않았다. 사용자 결정 필요.
- 남은 일: app.py의 공통 함수(세션 확인 래퍼, 화면 정보, 견적 래퍼 등)는 연결 코드로 남겼다. 독립 검토.

## 2026-11-27 (화면 폴더를 백엔드와 분리)
- 한 일: 화면 파일(it_web/static)을 최상위 frontend/ 폴더로 옮겼다. 백엔드(it_web/)는 그대로다. app.py는 FRONTEND 경로를 쓰고, /static 주소는 그대로라 화면 안의 링크는 바뀌지 않았다.
- 검증: 테스트 33개 파일 통과. 주요 화면 경로 17개가 이전과 같은 응답을 준다(리다이렉트 포함). 실제 세션 파일은 비어 있다. 옛 파일 복사본: .superpowers/sdd/2026-11-27-frontend-backup-static/.
- 결정: 같은 서버에서 폴더만 나눴다(완전 분리는 하지 않음). CLAUDE.md에 두 폴더의 역할을 적었다.

## 2026-11-27 (CLAUDE.md를 현재 구조에 맞춤)
- 한 일: 아키텍처 설명(IT 파이프라인 삭제, 행사 흐름, 세션, 프롬프트 캐싱), 계층별 코드 구조와 규칙, 테스트 실행 방법과 실제 데이터 파일 격리 규칙을 CLAUDE.md에 반영했다.
- 결정: 테스트 파일 33개를 직접 실행하는 방법을 명령에 적었다(pytest 없음).

## 2026-11-27 (로그인과 세션 3개 라우트 이전, 13차 · 마지막 묶음)
- 한 일: 로그인, 로그아웃, 내 정보와 세션 확인(만료, 역할)을 domain(역할, 만료, 권한 문구), application(AuthService), ports(LoginGuard, SessionRegistry), adapters, routers, container로 옮겼다. 손님 보호 미들웨어는 서비스의 손님 세션 확인을 쓴다. app.py 1,009 → 953줄(쓰이지 않는 도우미 정리 포함).
- 검증: 로그인 시나리오 17개 차이 없음(세션 응답의 IT 칸 4개는 앞선 삭제 때문이며 제외해 비교). 테스트 32개 파일 종료 코드 0. 라우트 75개(삭제 전과 같음).
- 세션 화면 정보(session_view)도 application/session_view.py로 옮겼다. app.py는 941줄.
- 독립 검토(로그인·삭제): 테스트가 실제 세션 파일(data/sessions.json)에 로그인 토큰을 쓰고 있었다. 모든 테스트와 시나리오를 임시 폴더로 바꾸고, 실제 파일의 테스트 토큰 14개를 비웠다. 이전 내용은 복구할 수 없다(테스트가 만든 토큰만 있었다). 로그아웃·만료 HTTP 검사를 추가했다.
- 남은 정리: prompts.py와 평가 도구(IT 기준 프롬프트), 데이터의 자산 항목, CLAUDE.md의 구조 설명.

## 2026-11-27 (IT 문의 삭제, 사용자 승인)
- 한 일: IT 문의 기능을 삭제했다. /it 페이지와 index.html, /api/reanalyze, IT 도구 호출 루프와 분류·추출·채점 단계, IT 세션 칸(대화 기록, 자산 칸, 사실 기록, 보류 문의), 관련 응답 칸을 지웠다. 백업은 .superpowers/sdd/2026-11-27-delete-it-backup/에 있다.
- 동작 변화(삭제에 따른 것): POST /api/chat에 domain이 event가 아니면 400을 준다. 세션 응답에서 assets, slots, turns, window_turns가 빠지고, 행사 응답에서 slots가 빠졌다. 화면은 이 칸들을 쓰지 않는다(확인함).
- 검증: 테스트 32개 파일 모두 통과. 라우트 75개(제거: /it, /api/reanalyze). 제안 시나리오 39개 차이 없음.
- 남긴 것(별도 결정): prompts.py(평가 도구 it_web/eval/eval_classify.py가 쓰는 기준 프롬프트), users_db.json의 자산 항목(데이터), CLAUDE.md와 docs/HISTORY.md 이전 기록의 IT 설명.

## 2026-11-27 (평가표 화면 1개 라우트 이전, 12차)
- 한 일: 평가 보고서 화면을 application(EvaluationPageService), adapters(파일 읽기), routers, container로 옮겼다. 보고서가 없으면 기존과 같은 404 문구를 낸다. app.py 1,295 → 1,297줄(평가 표 화면 라우트 제거, 조립과 오류 처리 추가).
- 검증: 평가 시나리오 2개(보고서 없음, 있음)가 이전 코드와 같다. 테스트 32개 파일 종료 코드 0. 라우트 77개 일치. 단위 테스트와 HTTP 검사 포함.
- 남은 일: IT 문의 파이프라인(설계 결정 필요), 로그인·세션·/api/me(마지막).

## 2026-11-27 (분석과 대화 초기화 2개 라우트 이전, 11차)
- 한 일: 마지막 분석 결과 보기와 대화 초기화를 domain(빈 확인 칸), application(session_state), routers로 옮겼다. app.py 1,303 → 1,295줄.
- 검증: 테스트 31개 파일 종료 코드 0. 시나리오 6개 차이 없음. 라우트 77개 일치.
- 독립 검토(고객·대시보드·세션): 쓰이지 않는 _user, QUEUE_EXCLUDED 별칭, Response import를 지웠고, Session 기본 칸을 domain 값으로 바꿨다. 고객·보고서·분석·초기화의 HTTP 검사를 추가했다. 라우트 표는 경로 70개·메서드 77개로 세었다(이전 비교와 같은 기준).
- 남은 일: IT 문의 파이프라인(채팅, 재분석, 도구 호출 루프, 세션 사실 기록)은 LLM 호출과 상태가 얽혀 있어 별도 설계 결정이 필요하다. 평가 화면, 로그인·세션·/api/me(마지막).

## 2026-11-27 (대시보드와 보고서 2개 라우트 헥사고날 이전, 10차)
- 한 일: 대시보드 요약 지표와 보고서 엑셀을 domain(상태 집계, 확정률, 장비 정렬, 기간 집계), application(DashboardService), routers, container로 옮겼다. 옛 본문 2개를 삭제했다. app.py 1,380 → 1,303줄.
- 검증: 테스트 29개 파일 종료 코드 0. 대시보드와 보고서 시나리오 5개 차이 없음(보고서는 바이트 길이). 라우트 77개 일치.
- 다음 할 일: 남은 것은 IT 문의, 평가 화면, 로그인·세션(마지막). 고객 관리와 대시보드 검토 결과 반영.

## 2026-11-27 (고객 관리 4개 라우트 헥사고날 이전, 9차)
- 한 일: 고객 목록, 추가, 상세, 수정을 domain(입력 오류 코드), application(CustomerService), ports(CustomerBook), adapters, routers, container로 옮겼다. 옛 본문과 모델을 삭제했다. app.py 1,403 → 1,380줄.
- 검토 반영(8차 설정): 예외 검사가 빠진 테스트를 고치고 HTTP 검사를 추가했다. 쓰이지 않는 import를 지웠다.
- 검증: 테스트 28개 파일 종료 코드 0. 고객 시나리오 14개 차이 없음. 라우트 77개 일치.
- 다음 할 일: 고객 관리 검토 결과 반영. 남은 것은 대시보드·보고서, IT 문의, 평가 화면, 로그인·세션(마지막).

## 2026-11-27 (설정과 데모 초기화 3개 라우트 헥사고날 이전, 8차)
- 한 일: 부가세율 조회와 변경, 데모 초기화를 domain(범위, 확인 문구, 기본값), application(SettingsService), ports, adapters(설정 파일, 데모 파일), routers, container로 옮겼다. 옛 본문과 모델 2개를 삭제했다. app.py 1,480 → 1,403줄.
- 검토 반영(7차 달력·대기열): HTTP 검사를 추가했고, 대시보드의 확인 필요 규칙을 대기열과 같은 함수로 바꿨다.
- 검증: 테스트 27개 파일 종료 코드 0. 설정 시나리오 14개와 대시보드 시나리오 차이 없음. 라우트 77개 일치.
- 다음 할 일: 설정 검토 결과 반영. 남은 것은 IT 채팅, 평가·분석 화면, 로그인·세션·/api/me(마지막).

## 2026-11-27 (달력과 검토 대기열 2개 라우트 헥사고날 이전, 7차)
- 한 일: 일정 화면 데이터와 검토 대기열을 domain(대기열 제외 상태, 검사 항목 선택, 정렬, 일정 항목 모양), application(ScheduleService), routers, container로 옮겼다. 옛 본문을 삭제했다. app.py 1,480 → 1,435줄.
- 검증: 테스트 24개 파일 종료 코드 0. 일정 시나리오 9개 차이 없음. 라우트 77개 일치.
- 독립 검토(할 일 묶음): HTTP 검사 부족을 지적받아 test_tasks_http를 추가했고, 미사용 import를 지웠다.
- 다음 할 일: 달력·대기열 검토 결과 반영. 다음 묶음 정하기(로그인·세션·/api/me는 마지막, 설정·데모 초기화, IT 채팅, 평가·분석 화면).

## 2026-11-27 (할 일 8개 라우트 헥사고날 이전, 6차)
- 한 일: 현장 체크리스트(조회, 추가, 수정, 삭제), 할 일 목록, 담당자(조회, 추가, 삭제)를 domain(기한 기본값, 담당자 오류 코드), application(TaskService), ports(TaskStore), adapters, routers, container로 옮겼다. 옛 본문과 모델 3개, _event_due를 삭제했다. app.py 1,560 → 1,480줄.
- 검증: 테스트 22개 파일 종료 코드 0. 할 일 시나리오 24개 차이 없음. 라우트 77개 일치.
- 다음 할 일: 독립 검토 결과 반영, 다음 묶음 정하기(달력·대기열, 로그인·세션·/api/me).

## 2026-11-27 (자원 관리 5개 라우트 헥사고날 이전, 5차)
- 한 일: 장소·장비 목록, 추가, 수정을 domain(입력 검사, 예시 단가 유지), application(ResourceService), ports(ResourceBook), adapters, routers, container로 옮겼다. 옛 본문과 검사 함수, 모델 2개를 삭제했다. app.py 1,651 → 1,560줄.
- 검증: 테스트 20개 파일 종료 코드 0. 자원 시나리오 20개 차이 없음(최종 목록 전체 포함). 라우트 77개 일치. 운영 문서 검토(독립)의 지적 중 모델 호출 인자 검사와 HTTP 404 매핑 검사를 추가했다.
- 결정: 설계 승인은 사용자 지시로 기록하고 원장으로 진행. 자원 시나리오는 파일 쓰기를 막아 실제 자원 파일을 보호했다.
- 독립 검토: Critical·Important 없음. 지적 중 HTTP 검사(404·409 본문, 쓰기 반영, 401)와 타입 표기를 반영했다. 테스트 21개 파일 종료 코드 0.
- 다음 할 일: 다음 묶음 정하기(할 일, 달력·대기열, 로그인·세션).

## 2026-11-27 (운영 문서 5개 라우트 헥사고날 이전, 4차)
- 한 일: 견적, 견적 엑셀, 계약서, 청구서, 회신 문안을 domain(견적 계산, 계약서와 청구서 본문, 회신 입력 글), application(DocumentService), ports, adapters, routers, container로 옮겼다. 옛 본문 5개를 삭제했다(def 블록까지). app.py 1,799 → 1,651줄.
- 검증: 테스트 17개 파일 종료 코드 0. 문서 시나리오 26개(견적, 확정 전 계약·청구 400, 회신 문안 입력 글과 모델 인자, 빈 문안 502, 대시보드, 인증) 차이 없음. 라우트 77개 일치. 견적 엑셀은 길이가 시각 때문에 달라져 길이만 비교했다.
- 결정: 설계 승인은 사용자 지시("추천대로 계속")로 기록. /event/contract, /event/invoice 페이지와 대시보드는 그대로 두었다.
- 다음 할 일: 독립 검토 결과 반영, 다음 묶음 정하기(할 일, 달력·대기열, 자원, 로그인·세션).

## 2026-11-27 (운영 제안 관리 9개 라우트 헥사고날 이전, 3차)
- 한 일: 목록, 상세, 콜시트, 삭제, 손님 연결, 상태(확정 포함), 담당자, 메모, 할인을 domain(상태 목록, 날짜와 장비 읽기, 확정 계획, 출처 이름), application(ProposalService), ports, adapters, routers, container로 옮겼다. app.py의 헬퍼 3개와 모델 5개를 domain과 라우터로 옮겼다(1,972 → 1,926줄).
- 검증: 테스트 15개 파일 종료 코드 0. 운영 제안 시나리오 39개(확정 거절 경로 전부, 장비 부족, 내부 예약, 취소, 삭제, 손님 연결, 필터, 인증 실패)가 이전 코드와 같다. 콜시트는 같은 입력을 세 번 돌려도 크기가 5797~5799바이트로 달라져(xlsx 내부 시각) 바이트 비교 대신 길이를 기록했다. OpenAPI 경로 77개 일치.
- 결정: 설계에 따라 확정 거절 순서와 메시지를 그대로 두었다. 사용자 지시("추천하는대로 계속")를 설계 승인으로 기록했다. 계획 문서는 따로 쓰지 않고 원장으로 대신했다.
- 다음 할 일: 독립 검토 결과 반영, 다음 묶음 후보 정하기(견적·계약·청구·회신, 할 일, 달력·대기열, 자원, 로그인·세션).

## 2026-11-27 (손님 계정 13개 라우트 헥사고날 이전, 2차)
- 한 일: 손님 본인 7개, 가입과 운영 처리 5개, 미가입 정리 1개를 domain(규칙), application(AccountService), ports, adapters, routers, container로 옮겼다. app.py는 해당 본문과 모델을 뺐다(2,183줄 → 1,972줄).
- 검증: 테스트 13개 파일 종료 코드 0. TZ를 UTC, America/New_York, Asia/Seoul로 바꿔도 계정 테스트 통과. 동등성 비교 45개 시나리오 차이 없음(토큰, ID, 시각 정규화). OpenAPI 경로 77개 일치.
- 발견과 수정: 라우터를 파일 끝에 붙이면 /api/customers/{customer_id}가 /api/customers/pending을 가로채 422가 났다. 조립 위치를 고객 라우트 앞으로 옮겨 해결. 설계 문서의 "11개"는 13개로 정정.
- 독립 검토(opus): Critical·Important 없음. 시간대 의존 테스트, 탈퇴 순서 검사, 독스트링과 매개변수 정리는 고쳤다. 정리 중 세션 파일 쓰기 횟수는 보류(최종 데이터 동일).
- 결정: 승인·반려 결정은 현재 상태를 보지 않음(기존 동작 유지). 상태 전이 규칙 추가는 범위 밖.
- 다음 할 일: 다음 묶음(로그인·세션·/api/me, 또는 운영 제안 관리) 범위 정하기.

## 2026-11-27 (손님 제출 경로 헥사고날 이전)
- 한 일: 미가입 제안, 손님 파일 업로드, 행사 채팅의 제출 규칙을 domain(순수 규칙), application(유스케이스), ports, adapters, routers, container로 옮겼다. app.py는 채팅의 IT 분기와 나머지 기능을 그대로 두고 제출 관련 본문을 뺐다(2,253줄 → 2,183줄).
- 검증: 테스트 10개 파일 종료 코드 0. 응답 시나리오 31개를 이전 코드(pre_hex 복사본)와 비교해 차이가 타임스탬프와 토큰뿐임을 확인. 독립 리뷰어(Critical·Important 없음).
- 결정: 설계와 다른 점 — 분석기 포트가 Actor를 받고 세션 손잡이는 어댑터만 읽음, 서비스가 전체 결과를 돌려주고 뷰는 라우터가 적용, 채팅 라우트는 app.py에 남김, 손님 한도를 서비스 경로(채팅·업로드)에도 적용. 상세는 .superpowers/sdd/2026-11-27-submission-hex/progress.md.
- Minor 정리(사용자 승인): 중복 상수를 domain 한 곳으로, 미사용 코드 제거, 포트 타입 명시, 값 전달을 호출 시점 조회로 바꿈, 금지 import 검사가 실제로 잡는지 확인, HTTP 라우트 테스트 3개와 분석 실패 테스트 추가. 테스트 11개 종료 코드 0, 응답 31개 시나리오 동일.
- 동시성 한도(사용자 결정 B): 미가입 제안 수를 분석 전에 예약하고, 저장 후 돌려주거나 실패 시 돌려준다. 주소 한도 확인도 원자화. 동시 요청 20개에서 정확히 5개 허용, 예약 없이 같은 테스트를 돌리면 20개 모두 통과해 테스트가 실제로 잡는 것을 확인.
- 다음 할 일: 나머지 기능 이전 범위 정하기.

## 2026-11-27 (리버스 프록시 IP 전달 확인)
- 한 일: 저장소에는 배포 설정(nginx, Docker, gunicorn 등)이 없어 확인할 수 없었다. 대신 uvicorn 0.54.0의 기본값을 임시 서버로 확인했다. 기본값은 proxy_headers=True, forwarded_allow_ips=127.0.0.1이다. 127.0.0.1에서 온 요청의 X-Forwarded-For는 실제 클라이언트 IP로 바뀌고, 앱의 request.client.host가 그 값을 본다. 임시 서버는 끝냈다.
- 결과: 같은 장비의 프록시(127.0.0.1)는 설정 없이 실제 IP를 준다. 다른 장비의 프록시는 모든 손님이 프록시 IP 하나로 묶여 주소당 제한이 공유된다.
- 결정: 코드는 바꾸지 않았다. 다른 장비 프록시라면 `--forwarded-allow-ips <프록시 IP>`를 쓴다. `*`는 쓰지 않는다(직접 접속으로 주소를 위조할 수 있다).
- 확인하지 못한 것: 실제 운영 프록시 설정, 다중 주소가 든 X-Forwarded-For의 처리 순서.
- 다음 할 일: 운영 프록시 설정을 알려 주면 확인. 카운터 저장 방식 결정.

## 2026-11-27 (미가입 제한 우회 수정, 비밀번호 찾기와 IP 제한 결정)
- 결정 (사용자 승인): 비밀번호 찾기는 운영팀이 새 비밀번호를 정해 주는 방식(이메일 발송 없음). 미가입 제안은 계정당 5건, 주소당 1시간 20건.
- 발견: 미가입 계정으로 로그인하면 채팅(행사 도메인)과 파일 업로드로 계정당 5건 제한을 넘을 수 있었다. 재현: 9건 저장됨. 원인은 제한이 `/api/guest/proposal`에만 걸려 있었기 때문이다.
- 한 일: `require_can_submit`이 미가입 계정에 계정당 건수와 주소당 시간당 제한을 함께 보도록 했다. 채팅(행사)과 파일 업로드가 이 함수를 같은 방식으로 쓴다. 재현 후 5건만 저장되는 것을 확인했다.
- 테스트: test_guest.py에 채팅 우회 회귀 테스트를 추가했다. 테스트마다 주소 카운터를 비우도록 cleanup에 넣었다(테스트 클라이언트는 모두 같은 주소라 누적되어 다른 테스트가 429로 실패했다). 테스트 8개 파일 전부 종료 코드 0.
- 한계: 주소 카운터는 메모리에만 있어 서버 재시작 때 초기화된다. 리버스 프록시 뒤에서는 실제 IP가 아닐 수 있다. 자동 입력 방지는 아직 없다.
- 다음 할 일: 카운터 저장 방식과 실제 IP 전달 확인, 자동 입력 방지 필요 여부 결정, 브라우저 점검.

## 2026-11-27 (손님 화면 파일 업로드 확인과 문서 정정)
- 정정: 앞선 문서 동기화에서 손님 화면 파일 업로드가 없다고 적었는데 틀렸다. `/my`에는 이미 파일 보내기 칸(`file-in`, `file-btn`)이 있고 `/api/proposals/upload`를 호출한다. SPEC, STATE에서 해당 미완료 항목을 완료로 고쳤다.
- 검증: test_remaining.py 전체 통과(손님 파일 업로드 테스트 포함). `/my` 화면 스크립트 문법 확인(node --check 통과). 브라우저에서 실제 업로드를 눌러 본 것은 아니다.
- 다음 할 일: 비밀번호 찾기, 미가입 IP 제한, 자동 입력 방지 기준 정하기. 브라우저 점검은 사용자 확인 필요.

## 2026-11-27 (문서 동기화: 손님 권한 완료 상태 반영)
- 한 일: 어제 손님 권한 작업이 SPEC과 STATE에 빠져 있어 반영했다. SPEC에 손님 권한 완료 기준 5개(체크)와 미완료 3개를 넣고, 범위에 손님 권한을 추가했다. STATE를 다시 썼다(30줄 이내). 테스트 실행 방법을 pytest가 아니라 파일 직접 실행으로 바로잡았다(pytest 미설치).
- 검증: 손님 권한 테스트 8개 파일(core, roles, customer, customer_data, customer_security, guest, lifecycle, remaining) 모두 "모두 통과" 출력을 확인했다. 실행 종료 코드는 확인하지 못했다(출력 끝만 봤다).
- 결정: 손님 화면 브라우저 점검과 파일 업로드 칸은 미완료 항목으로 남겼다. 점검은 사용자가 직접 해야 한다.
- 다음 할 일: 브라우저 점검, 업로드 칸 결정, 비밀번호 찾기와 미가입 IP 제한 기준 정하기.

## 2026-11-26 (운영자 로그인에 비밀번호 적용)
- 한 일: 운영자 로그인도 비밀번호를 요구한다. 손님과 같은 확인 함수를 쓰고, 없는 ID와 틀린 비밀번호는 같은 401 응답을 준다. 실패 5회면 15분 잠금(손님과 같은 규칙). 비밀번호가 아직 없는 운영자 계정은 409로 막는다. 운영자 화면(event.html)과 IT 화면(index.html)의 로그인 칸에 비밀번호 입력을 넣었다. 비밀번호 설정 도구 it_web/set_staff_password.py를 만들었다(화면에 비밀번호를 보이지 않고 해시로만 저장).
- 검증: 테스트 전부 통과(운영자 로그인 테스트는 임시 비밀번호로 확인). 실제 사용자 파일은 건드리지 않았다. 서버에서 비밀번호 없는 운영자 로그인이 409로 막히는 것을 확인했다.
- 중요: 실제 운영자 계정 1, 2에는 아직 비밀번호가 없다. 지금은 운영자 로그인이 막혀 있다. 운영자가 직접 터미널에서 set_staff_password.py를 실행해 비밀번호를 정해야 한다.
- 확인: 운영자가 비밀번호를 설정했고(해시 저장 확인), 운영자 화면 로그인이 되는 것을 직접 확인했다.
- 다음 할 일: 손님 화면(/my)과 운영자 화면 브라우저 점검, 파일 업로드 화면 추가 여부.

## 2026-11-26 (계정 수명: 알림, 탈퇴, 미가입 정리, 반려 사유와 정지)
- 한 일: 승인, 반려, 정지, 재개 결과를 손님 계정의 알림으로 남긴다(이메일과 문자는 보내지 않음). 손님은 로그인하면 읽지 않은 알림을 보고 확인할 수 있다. 반려와 정지는 사유를 적어야 하고 손님에게 보인다. 손님 탈퇴는 비밀번호 확인 후 계정을 지우고, 제안 기록은 운영 기록으로 남기되 주최사 연결을 끊는다. 운영팀은 180일 이상 쓰지 않은 미가입 계정을 한 번에 정리할 수 있다(제안 기록 유지, 연결만 끊음). 정지된 손님은 로그인은 되지만 제안을 낼 수 없다. 손님 정보 수정 화면을 추가했다.
- 구현 중 발견: 정리 기준을 만들 때 시간 모듈 이름을 잘못 써서 고쳤다. 테스트는 제안이 최근 활동 중인 미가입 계정은 지우지 않는다는 것을 확인한다.
- 검증: test_lifecycle.py 3건과 전체 묶음(test_customer, test_customer_data, test_customer_security, test_remaining, test_guest, test_roles, test_core) 모두 통과. 실제 사용자 파일에 test_ 계정이 없고 운영자 비밀번호도 그대로다. 서버 재기동 후 손님 화면 200.
- 한계: 알림은 손님이 로그인해야 보인다(실시간 알림 없음). 정리 버튼은 수동이다(자동 실행은 없음).
- 다음 할 일: 브라우저에서 실제 화면을 눌러 보는 점검(도구 권한이 필요).

## 2026-11-26 (남은 일 마무리)
- 한 일: 손님 화면에 제안서 파일 업로드와 비밀번호 바꾸기를 넣었다. 운영 승인 화면에 손님 비밀번호 새로 정하기를 넣었다(이메일 발송 없이 운영팀이 정해 준다). 세션은 8시간 동안 쓰지 않으면 끝난다. 미가입 제안은 같은 주소에서 1시간에 20건까지만 받는다. 손님 비밀번호를 바꾸면 다른 기기의 로그인은 끊긴다.
- /it 화면: 사용자 요청으로 이미 꺼져 있다. 손님은 IT 문의를 보낼 수 없다. 코드는 남겨 두었다.
- 검증: test_remaining.py 5건 통과, 나머지 전체 테스트 통과(손님 보안 점검의 메뉴 검사는 손님 업로드 주소를 잘못 막는 문제가 있어서 고쳤다). 실제 사용자 파일에 테스트 계정이 남지 않았고 운영자 비밀번호는 그대로다. 주요 페이지 응답 확인.
- 확인하지 못한 것: 브라우저에서 눌러 보는 점검. 자동 브라우저 설치가 허용되지 않아 실행하지 못했다. 이 부분은 사용자가 직접 해야 한다.
- 남은 것: 브라우저 점검 한 가지뿐이다.

## 2026-11-26 (추천 순서 진행: 점검, 출처 표시, 손님 목록, 문서 갱신)
- 1단계 브라우저 점검: 자동 브라우저(Playwright)와 Chromium 설치가 허용되지 않아 실행하지 못했다. 대신 손님, 승인, 첫 화면의 스크립트가 찾는 요소가 모두 페이지에 있는지 정적으로 확인했다(누락 없음). 실제 클릭 점검은 사용자가 직접 해야 한다.
- 3단계 운영 화면: 제안 목록에 출처를 표시한다(운영팀 입력, 미가입 손님, 손님 · 주최사명). 테스트 추가.
- 4단계 고객 관리: 가입한 손님 계정 목록을 고객 관리 화면에 보기 전용으로 넣었다(GET /api/customer-accounts, 운영자 전용, 미가입 계정은 제외). 테스트 추가.
- 5단계 손님 목록과 상세, 6단계 채팅 응답 분리: 이미 구현되어 있음을 확인했다(테스트 통과).
- 문서: docs/AUTH_CUSTOMER.md에 구현 현황과 결정 변경(미가입 두 길, 운영자 비밀번호)을 추가했다.
- 검증: 손님, 고객 데이터, 미가입, 권한, 역할, 핵심 테스트 모두 통과. 실제 사용자 파일에 테스트 계정이 남지 않았다. 서버 응답 확인(/, /my, /event, /event/approvals, /event/customers 모두 200).
- 남은 일: 브라우저 점검, 손님 화면 파일 업로드, 비밀번호 변경과 찾기, 세션 만료, 미가입 IP 제한, /it 정리.

## 2026-11-26 (미가입 연락처 처리 확정)
- 결정 (사용자): 미가입 연락처는 제안 내용에만 쓴다. 계정에는 저장하지 않는다.
- 한 일: 미가입 입력 칸의 안내와 접수 완료 메시지에 "연락처는 제안 내용에 적어 달라, 계정에는 남지 않는다"는 내용을 넣었다. 서버는 이미 연락처를 계정에 저장하지 않으므로 코드 변경은 없다.
- 검증: 미가입 테스트 통과.
- 다음 할 일: 운영 화면에서 미가입 제안의 연락처가 제안 내용으로만 보이는지 확인.

## 2026-11-26 (미가입 정정: 정보 저장 없이 ID와 비밀번호만)
- 정정 (사용자): 미가입은 가입 정보를 저장하지 않고, 아이디와 비밀번호만 정해 바로 제안을 내는 것이다. 앞서 만든 미가입은 주최사, 담당자, 연락처를 저장해서 사실상 가입과 같았다.
- 한 일: 미가입 입력을 ID, 비밀번호, 제안 내용으로 줄였다. 미가입 계정에는 ID와 비밀번호 해시만 저장한다(주최사, 담당자, 연락처는 저장하지 않는다). 같은 ID와 비밀번호로 다시 들어와 보낸 제안의 상태를 본다. 손님 화면의 미가입 입력 칸도 같은 항목으로 바꿨다.
- 결과와 한계: 미가입 제안에는 연락처가 저장되지 않는다. 운영팀이 연락할 방법은 제안 내용에 적힌 연락처뿐이다. 이 점을 손님에게 안내해야 한다(화면 안내 문구에 넣었다).
- 검증: 미가입 테스트에서 주최사와 연락처 필드가 저장되지 않는 것을 확인했다. 전체 테스트 통과, 실제 사용자 파일에 테스트 계정이 남지 않았다.
- 다음 할 일: 미가입 연락처 문제를 어떻게 풀지 결정(접수 안내에 연락처를 쓰도록 할지, 운영 연락 방법을 따로 둘지).

## 2026-11-26 (운영팀 손님 승인 화면)
- 한 일: 손님 승인 화면(/event/approvals)을 만들었다. 운영 계정으로 로그인하면 승인 대기 손님 목록(주최사, 담당자, 연락처, 신청일)이 나오고, 승인과 반려 버튼으로 처리한다. 운영 화면 메뉴에 "손님 승인" 링크를 추가했다. 목록과 처리는 운영 계정 API로만 되고, 손님 계정은 막힌다.
- 검증: 승인 화면 응답 200, 화면 스크립트 문법 확인, 손님 가입 승인 테스트와 나머지 전체 테스트 통과. 실제 사용자 파일에 테스트 계정이 남지 않았다.
- 확인하지 못한 것: 브라우저에서 승인과 반려 버튼을 직접 눌러 보는 확인은 아직 하지 않았다.
- 다음 할 일: 손님 화면과 승인 화면 브라우저 점검.

## 2026-11-26 (손님 진입 정리: 가입과 미가입 두 길)
- 결정 (사용자): 가입과 미가입을 나눈다. 가입하면 주최사 정보가 저장된다. 미가입은 가입 없이 제안을 내되, 처음 낸 ID와 비밀번호로 다시 로그인해 진행 상태를 본다. 첫 화면(/)은 손님(/my)과 운영팀(/event) 입구를 나눠 보여 준다.
- 한 일: 미가입 제안 API(POST /api/guest/proposal)를 만들었다. 처음이면 입력한 ID와 비밀번호로 미가입 계정을 만들고 제안을 저장한다. 같은 ID로 다시 쓰면 비밀번호가 맞을 때만 그 계정에 제안을 더한다. 가입한 ID로는 미가입 제안을 쓸 수 없다(409). 미가입 계정은 승인 없이 제안을 낼 수 있고, 제안 수는 5건으로 제한한다. 손님 화면(/my)에 "가입 없이 제안하기" 입력 칸을 추가했다.
- 가정 (확인 필요): 미가입 제안은 승인 없이 바로 접수된다. 가입 계정은 기존처럼 운영팀 승인을 거친다. 이 가정이 맞는지 확인이 필요하다.
- 검증: test_guest.py 8건 통과, 기존 손님, 역할, 핵심 테스트 모두 통과. 실제 사용자 파일에는 테스트 계정이 남지 않았다.
- 남은 위험: 제안 수 제한은 계정 기준이라, 같은 사람이 ID를 여러 개 만들면 우회할 수 있다. IP 기준 제한과 자동 입력 방지는 아직 없다.
- 다음 할 일: 운영팀 승인 화면, 손님 화면 브라우저 점검.

## 2026-11-26 (손님 권한 구현 7단계: 손님 화면 /my)
- 한 일: 손님 화면(/my)을 만들었다. 로그인, 가입, 승인 대기 안내, 새 제안 보내기(승인 후에만 보임), 보낸 제안 목록, 상세, 접수 상태 제안 취소를 한 페이지에서 한다. 운영자 메뉴와 운영자 주소는 넣지 않았다. 로그인 토큰은 세션 저장소(탭을 닫으면 사라짐)에 둔다.
- 검증: 페이지 응답 200, 운영자 링크 없음(테스트에 추가), 스크립트 문법 확인(node --check 통과). 손님 권한 테스트와 나머지 테스트 모두 통과. 실제 사용자 파일은 건드리지 않았다.
- 확인하지 못한 것: 브라우저에서 직접 눌러 보는 확인은 아직 하지 않았다.
- 남은 위험: 운영자 로그인은 ID만으로 된다. 손님 제안은 운영자 자원 풀에 저장된다. 파일 업로드는 손님 화면에 아직 없다(API는 있다).
- 다음 할 일: 운영자 로그인 방식 정리(비밀번호 적용), 손님 화면 브라우저 점검, 파일 업로드 화면 추가 여부 결정.

## 2026-11-26 (손님 권한 구현 5·8단계: 권한 최종 점검)
- 정정: 이전 항목에서 5단계를 "고객 관리 정리"라고 적었는데, 설계 문서(docs/AUTH_CUSTOMER.md)의 5단계는 "손님 목록과 상세 API"다. 이 API와 6단계(채팅 응답 분리)는 4단계에서 이미 만들었다. 이번에는 5단계를 확인하고 8단계(권한 테스트)를 했다.
- 한 일: 앱에 등록된 모든 /api/ 경로(GET, POST 등)를 손님 세션으로 두드려 403인지 확인했다. 허용 목록(채팅, 파일 업로드, 로그인, 내 정보)과 /api/my/ 밖의 경로는 모두 403이어야 한다. 로그인 없는 요청은 모든 경로에서 데이터가 나가지 않아야 한다. 손님 응답에 운영자 전용 필드(조건 검사, 점수, 담당자, 메모, 이력, 할인율)가 없는지 확인했다. 다른 손님 제안 번호는 없는 번호와 같은 404로 응답한다.
- 검증: test_customer_security.py 6건 통과. 손님 가입과 승인 테스트, 손님 제안 테스트, 역할 테스트, 핵심 테스트 모두 통과. 실제 사용자 파일은 건드리지 않았다.
- 남은 위험: 운영자 로그인은 ID만으로 된다. 손님 제안은 운영자 자원 풀에 저장된다. 손님 화면(/my)은 아직 없다(설계 7단계). 손님 화면을 만들기 전에는 손님이 API로만 쓸 수 있다.
- 다음 할 일: 7단계 (손님 화면 /my), 그리고 운영자 로그인 방식 정리(운영자 설계와 함께).

## 2026-11-26 (손님 권한 구현 4단계: 제안을 주최사 기준으로 분리)
- 한 일: 제안에 owner_customer_id(낸 손님의 주최사 ID)를 추가했다. 손님이 낸 제안은 자원 검사를 위해 운영자 풀(AGENCY_POOL_ID = 사용자 1)의 장소와 장비로 검사하고, 주인 표시만 손님 주최사로 남긴다. 손님용 API를 추가했다: 목록(/api/my/proposals), 상세(/api/my/proposals/{id}, 손님에게 보이는 필드만), 취소(접수 상태일 때만). 손님 응답(채팅, 파일 업로드)은 분류, 추출 요약, 접수 안내만 담는다. 조건 검사, 점수, 답변 문장은 뺀다. 손님 계정이 호출할 수 있는 API 목록 밖의 /api/ 경로는 공통 미들웨어가 403으로 막는다. 손님은 IT 문의를 보낼 수 없다.
- 검증: test_customer_data.py 7건 통과(제안 주인, 다른 손님 제안 404, 손님의 운영자 API 차단, 운영자는 조건 검사를 그대로 봄, 접수 상태 취소만 허용, IT 문의 차단). test_customer.py, test_roles.py, test_core.py 모두 통과. 실제 사용자 파일과 제안 DB는 건드리지 않았다(임시 DB).
- 결정: 손님에게 행사 제안 답변 문장을 보여 주지 않고 접수 안내 문장만 보낸다. 답변 문장에 자원 충돌이 섞일 수 있어서다. 나중에 바꿀 수 있다.
- 남은 위험: 손님 제안이 운영자 풀과 같은 데이터에 저장된다(주인 표시로만 나뉜다). 손님 전용 자원이 생기면 다시 나눈다. 운영자 로그인은 아직 ID만으로 된다. 손님 화면(/my)은 7단계에서 만든다.
- 다음 할 일: 5단계 (고객 관리 기능을 주최사 기준으로 정리), 6단계 (채팅 응답 분리 점검), 7단계 (손님 화면 /my).

## 2026-11-26 (손님 권한 구현 3단계: 가입과 운영자 승인)
- 한 일: 손님 가입(POST /api/customer/signup)을 만들었다. 가입 계정은 승인 대기로 시작한다. 비밀번호는 PBKDF2-SHA256 해시로만 저장한다(표준 라이브러리). 로그인은 손님 계정만 비밀번호를 요구한다. 운영자 계정 로그인은 기존 방식(ID만)을 그대로 두었다. 실패 5회면 15분 잠금. 운영자는 승인 대기 목록을 보고 승인하거나 반려한다(연락처는 운영자 목록에서만 보인다). 승인 전에는 행사 제안(채팅, 파일 업로드)을 막는다.
- 구현 파일: it_web/customer_auth.py(해시, 가입 검사, 실패 제한), it_web/app.py(엔드포인트, 저장), it_web/tests/test_customer.py(8건).
- 검증: test_customer.py 8건, test_roles.py, test_core.py 모두 통과. 테스트는 실제 users_db.json에 쓰지 않는 것을 확인했다.
- 남은 위험: 운영자 계정의 로그인은 여전히 ID만으로 된다. 손님 제안은 아직 운영자와 같은 데이터 공간에 있다(4단계에서 주최사 기준으로 분리). 승인 후 손님이 내는 제안이 현재는 user_id 기준으로 저장된다.
- 다음 할 일: 4단계 (제안 데이터를 주최사 기준으로 옮기고, 손님 목록과 상세 API를 보이는 필드로만 만들기).

## 2026-11-26 (손님 권한 구현 2단계: 세션과 공통 확인)
- 한 일: 세션에 customer_id를 담았다. 세션 생성은 new_session 한 곳으로 모았다(로그인과 서버 재시작 때 같은 규칙). 요청 확인 공통 함수 auth(토큰, 허용 역할)를 만들었다: 로그인 없으면 401, 역할이 맞지 않으면 403. 세션 응답에 customer_id를 넣었다.
- 구현 중 발견: 세션 복구가 모듈을 읽는 시점에 실행되어, 생성 함수를 그보다 뒤에 두면 시작이 깨진다. 역할 관련 함수 묶음을 세션 복구 함수 앞으로 옮겨 해결했다.
- 검증: test_roles.py 7건 통과, test_core.py 전부 통과, 서버 재시작 후 로그인 응답 확인.
- 결정: 기존 기능의 엔드포인트에는 아직 auth를 붙이지 않았다(동작 변화 없음). 붙이는 작업은 3단계(손님 가입, 승인)와 함께 한다.
- 다음 할 일: 3단계 (손님 가입과 운영자 승인 흐름, 주최사 계정 만들기).

## 2026-11-26 (손님 권한 구현 1단계: 역할 모델)
- 한 일: 계정에 역할(customer, staff, dev)을 붙였다. 기존 계정 1, 2는 staff로 표시했다. 역할이 없거나 잘못되면 staff로 본다(기존 동작 유지). 세션 응답에 role을 넣었고, 역할로 막는 공통 함수 require_role을 추가했다.
- 검증: it_web/tests/test_roles.py 4건 통과, test_core.py 전부 통과. 서버를 다시 띄워 로그인 응답에 role이 나오는 것을 확인했다.
- 결정: 기존 기능에는 아직 역할 검사를 붙이지 않았다. 손님 전용 기능과 권한 검사는 2단계 이후에 붙인다.
- 다음 할 일: 2단계 (세션에 역할과 customer_id 담기, 요청 확인 공통화), 3단계 (손님 가입과 운영자 승인).

## 2026-11-26 (분류 v3 후보 시험, 채택하지 않음: 운영 프롬프트 v2 유지)
- 한 일: v2에 규칙 4·5를 넣은 v3(`llm_cls_v3.py`)를 만들어 개발 세트 5개에서 v2와 비교했다. 새 300건은 정답을 이미 본 세트라 비교에서 뺐다.
- 결과 1차 (규칙 4 원문, 참가자 본인이 연기하면 체험): 기본 187건 1.000 → 0.968(6건 하락). 참가자 무대 공연을 체험으로 답해 생긴 하락이다.
- 결과 2차 (수정안, 관객이 감상하는 참가자 공연은 공연, 수업 후 발표는 체험): 어려운 120건 0.983 → 0.992(+1), 경계 90건 0.989 → 0.978(-1), 2차 45건 1.000 → 0.978(-1), 쟁점 30건(허용 목록) 1.000 → 1.000, 기본 187건 1.000 → 0.984(-3). 기본 세트의 참가자 공연 문항(clt-124, 128, 130)은 수정안을 넣어도 여전히 체험으로 답했다.
- 결정: 분류 운영 프롬프트는 v2로 유지한다. v3는 채택하지 않는다. 참가자 무대 활동의 정답 기준은 승인된 규칙 4·5 상태로 두되, 프롬프트 문구만으로는 따라가지 못하므로 더 이상 프롬프트를 고치지 않는다.
- 주의: 모든 결과는 실행 한 번씩이다. 1건 차이는 우연일 수 있다.
- 다음 할 일: 참가자 무대 활동 규칙을 기본 세트 정답과 맞추는 작업은 별도로 한다(기본 세트 정답과 새 300건 B 10건의 기준이 충돌하므로 먼저 정리 필요).

## 2026-11-26 (새 300건 최종 평가, 분류 정답 재검토와 규칙 4·5, 공개 입찰공고 수집 시범)
- 최종 평가 (새 300건, 채택 버전, 정답 수정 전 기준): 추출 llm_extract_v7 필드 정확도 0.995(300건), 채점 llm_scoring_plan_v9 macro F1 0.978(300건, 계획 완성도 0.983, 운영 위험 0.990). 분류 llm_cls_v2는 정확도 0.840(299건)으로 낮았다.
- 분류 정답 재검토: 틀린 48건을 문장 기준으로 다시 읽었다(`llm_W1_work/eval/review_cls_new300.md`). 판매로 표시된 체험 문항 18건과 공연으로 표시된 체험 문항 3건이 문장과 맞지 않아 정답을 수정했다(승인). 모델 오류 12건, 혼합·애매 15건.
- 규칙 4(승인): 참가자가 무대에서 직접 연기·연주·노래하는 것이 목적이면 체험이다. 관객이 보러 오는 작품을 전문 출연진이 발표하면 공연이다. 해당 10건의 정답(체험)은 유지하고 모델 오류로 본다.
- 규칙 5(추천, 승인): 혼합 문항은 규칙 2(가장 구체적인 요청)와 규칙 4로 정한다. 체험으로 바꾼 것 3건(clg-016, 073, 078), 정할 수 없어 측정에서 제외한 것 3건(clg-020, 076, 237, `exclude: true`), 정답 유지 9건.
- 분류 정확도 (제외 3건 제외, 296건): 0.906(271/299) → 0.926(274/296). 남은 오류 22건은 참가자 무대 활동 10건(모델이 공연으로 예측), 공연을 체험으로 읽은 2건(037, 097), clg-074 1건, 혼합 문항 9건 중 일부다.
- 공개 입찰공고 수집 시범: 문화체육관광부 입찰공고 10건(pSeq 역순, 키워드 필터 제목 기준)과 코엑스 입찰공고 10건(목록 var_page 순회, 상세 링크 `/bidding/<slug>/`)을 수집했다. robots.txt는 두 사이트 모두 게시판 경로를 금지하지 않았다. 본문에서 메뉴 문구를 잘라냈고, 전화·이메일 잔존은 0건이다. 첨부는 모두 HWP라 파서가 없어 `failed.jsonl`에 기록했다.
- 제외 처리: 공사, 설치, 납본·수집, 온라인 홍보, 옥외광고, 등록 대행 등 행사 제안이 아닌 공고 8건을 `include: false`로 표시했다(삭제하지 않음). 남은 12건으로 브리프를 만들었다(`data/briefs.jsonl`, haiku 생성, 연락처는 [PHONE]만). 행사 유형은 대부분 "기타"이고 예산은 본문에 없어 비어 있다.
- 주의: 분류 정답은 제 판단과 규칙 기준이며 사람 검토가 없다. 재단 3순위 사이트(서울·경기)는 주소가 열리지 않아 아직 확인하지 못했다.
- 다음 할 일: 분류 남은 오류 22건 중 프롬프트로 고칠 수 있는 것(참가자 무대 활동 규칙 반영) 검토. 공고 첨부 HWP 파서 확보. 수집기에 제외 규칙 연결. 재단 사이트 확인.

## 2026-11-26 (요약 표 빈칸 채우기 완료, 새 300건 세트 생성, 채택 버전 최종 평가 준비)
- 한 일: 평가 페이지 요약 표의 빈칸을 모두 채웠다(추출·채점 전 모듈·세트 조합 실행, 429 오류 건은 순차 재실행). 빈칸은 0개다. 채점 값은 실행 당시 기록 대신 예측 파일과 현재 정답으로 다시 계산하도록 바꿨다. 기록 값과 정답 수정 후 값이 섞이던 문제를 없앴다.
- 채택 표시: 채점은 v9(승인된 루브릭 v5 기준 유지, v8에 항목별 확인 문구 추가)로 표시했다. v9가 v8보다 낮게 보이는 칸(검증 세트 0.977 vs 0.981)은 한 문항 차이이며, 채택 근거로는 약하다는 점을 정리 중이다.
- 새 세트: 분류 299건, 추출 300건, 채점 300건을 시드 20261126으로 만들었다. 채점 생성기는 승인된 결정(모임은 목적이 아님)을 반영해 고친 뒤 다시 만들었다. 분류 생성은 호출 수를 늘려 210건에서 299건으로 확장했다. 세 세트 모두 사람 검토가 없고, 이 세트는 최종 평가에만 쓴다(개발에 쓰지 않음).
- 세트 구성 표에 새 세트 3개를 추가했다.
- 최종 평가 (진행 중): 채택 버전만 순차 실행한다. 분류 llm_cls_v2, 추출 llm_extract_v7, 채점 llm_scoring_plan_v9. 결과는 이 항목에 추가할 예정이다.
- 다음 할 일: 최종 평가 결과 확인 후 이 항목에 수치를 기록하고 채택 버전을 확정한다.

## 2026-11-26 (채점 목표 0.95 시도: v6~v8, 정답 1건 수정, 요약 표 채우기)
- 한 일: 채점 기준 세트(scoring_eval)에서 v5가 0.929라 0.95 목표를 잡았다. 어려운 세트 150건(scoring_hard150)과 새 시드 검증 세트 150건(scoring_holdout150, dev와 문항 겹침 0)으로 오류를 분석했다. v5 오류의 대부분은 두 패턴이었다: "워크숍" 같은 행사 종류를 목적으로 인정하지 않은 것, "외부 참가자"를 외부 신호로 센 것. 이를 문구로 명확히 한 v6을 만들었다. v7은 "장비 언급이 없으면 신호"를 명시했다. v8은 승인된 결정을 반영했다.
- 결과 (macro F1): 기준 세트 v5 0.929 → v6 0.943 → v7 0.940 → v8 0.9499 (정답 수정 후 재계산: v5 0.940, v6 0.953, v7 0.950, v8 0.950). 검증 세트 v5 0.930, v6 0.981, v7 0.985, v8 0.981. 어려운 세트 v5 0.913, v6 0.983.
- 결정 (사용자 승인): (1) 펜션은 업체로 명시되지 않으면 외부 신호가 아니다. (2) "모임" 같은 말은 목적이 아니다. 활동을 나타내는 행사 종류(워크숍, 전시회 등)만 목적으로 인정한다. (3) sc-039 정답 운영 위험 0 → 1 (샘플 박스는 장비가 아니므로 장비 신호, 외부 물류 업체가 외부 신호). 정답 수정 전 백업은 스크래치패드에 있다.
- 주의: 정답 수정으로 v5 기준 점수가 0.929에서 0.940으로 바뀌었다. v6과 v8의 차이는 60건 기준 1~2건이라 의미 있는 차이로 보지 않는다. v5 검증 세트 값은 429 오류로 한 번 실패해 재실행했다. 채점 정답은 AI 판정과 제 규칙 기준이며 사람 검토가 없다.
- 요약 표: 추출·채점 빈칸을 채웠다(추출 37건 실행 중 재실행 3건 포함). 채택은 채점 v5로 두었고, v8 채택 여부는 아직 정하지 않았다.
- 추가 (v9, 사용자 승인): v9는 v8에 항목별 확인 절차 문구만 더했다(루브릭 기준 불변). 기준 세트 v9 1·2회 0.958, 3회 0.950이었다. 검증 세트 0.977.
- 추가 정답 수정 (사용자 승인): sc-033 운영 위험 1 → 2 (무대 설치는 장비 언급으로 보지 않으므로 장비 신호 1, 장소 미정 1, 외부 업체 계약 1로 3개). 정답 수정 전 백업은 스크래치패드에 있다.
- 정답 수정 후 기준 세트 재계산 (API 없음): v5 0.951, v6 0.942, v7 0.938, v8 0.961, v9 0.968·0.968·0.960. 정답 수정으로 v5도 0.95를 넘는다. 이것은 정답이 바뀐 결과이며 모델이 좋아진 것이 아니다. 사용자는 채택 버전을 아직 정하지 않았다.
- 다음 할 일: 목표는 최소 0.95, 최종 1.00이다. 기준 세트에 남은 오류(sc-012, sc-051: 장비 언급 없음 신호 누락)를 줄인다. 60건 세트는 한 문항이 1.6점 차이라 더 많은 문항이 필요하다. 채택 버전 결정을 사용자와 정한다.

## 2026-11-26 (분류 경계 사례 세트 90건, 프롬프트 비교, 정답 1건 수정)
- 한 일: 두 유형에 걸친 문의 90건(`cls_boundary90.jsonl`, 공연-체험·체험-판매·공연-판매 각 30건)을 `gen/make_cls_boundary.py`로 만들었다. hard120에서 llm_cls, llm_cls_v2, llm_cls_abl_examples, llm_cls_abl_rules를 비교했고(hard120은 네 프롬프트 모두 0.992), 경계 세트에서 각 3회 반복 실행(haiku, run 이름 bd90_*_r1~r3).
- 정답 검토: 틀린 3문항(bd-070, bd-072, bd-073)을 CLS_LABEL_RULES.md로 다시 봤다. bd-070·bd-073은 정답(공연) 유지, 모델 예측이 틀렸다. bd-072는 정답을 공연에서 판매로 고쳤다(요청 행위가 티셔츠 판매뿐이고 밴드 공연은 맥락으로만 언급됨).
- 결과(정답 수정 후 재채점, API 없음): llm_cls_v2 평균 0.989, llm_cls_abl_examples 0.989, llm_cls 평균 0.996(r1 1.000, r2·r3 0.989), llm_cls_abl_rules 평균 0.985(0.989, 0.978, 0.989). 네 프롬프트 모두 bd-072를 공연으로 예측하는 경우가 많았다.
- 결정: bd-072 정답은 판매로 확정하되 경계 문항으로 표시한다. 모델이 공연으로 읽는 경향이 있어 실제 경계 사례다. 수정 전 정답 기준 결과(0.982~1.000)는 기록용으로만 남긴다. run_meta.json의 지표는 수정 전 정답 기준이다. 정답 분포는 공연 29, 체험 30, 판매 31.
- 주의: 정답은 AI(제 판단)가 정했고 사람이 검토하지 않았다. 프롬프트 간 차이는 1~2건 수준이라 통계적으로 구분하기 어렵다.
- 다음 할 일: 최상위 프롬프트가 0.99 근처에서 흔들리므로 더 어려운 경계 문항을 추가하거나, 정답이 애매한 문항을 제외하는 기준(규칙 3)을 적용할지 정한다.

## 2026-11-25 (추출 v7 확정, 채점 어려운 세트 90건 생성)
- 추출: llm_extract_v7을 llm_W1_work 추출 기본 프롬프트로 확정. 새 세트 fresh64 haiku 장비 0.844, fresh60b 0.950.
- 채점: 루브릭 v5 규칙을 코드(gen/make_score_hard.py)로 옮겨 정답을 자동 계산한 90건 세트(scoring_hard90.jsonl)를 만들고 haiku로 실행(run 20261125-174417). 계획 완성도 1.000, 운영 위험 1.000, 파싱 실패 0.
- 해석: 세트가 너무 쉬워서 구분력이 없다. 문장이 템플릿이라 신호가 한눈에 보인다.
- 다음 할 일: 문장을 다양하게 바꾸고(간접 표현, 여러 문장에 흩어진 정보, 부정, 예정 표현 위치 변화) 더 어려운 세트를 만든다.

## 2026-11-25 (추출 v5~v9 개선, 소넷 비교, 모델 정책 결정)
- 한 일: 추출 장비 판단 규칙을 v5~v7로 고치고 v8·v9(예시 방식)를 시험. 정답 정리(일정 4건, 장비 기준). 채점기 수정(한글 수 1~299, 스무·가구·쌍 등 단위 추가, 정규식 한 번만 컴파일).
- 결과 (장비 / 전체 필드, haiku): v4 0.64~0.68 / 0.88~0.90 → v7 0.84~0.95 / 0.95~0.98 (세트마다 다름). v8·v9는 v7보다 낮음(장비 0.75, 0.90).
- 결과 (소넷, v7 프롬프트, 환경변수로만 지정): fresh64 장비 0.969 (haiku 0.844), fresh60b 장비 0.967 (haiku 0.950). 전체 0.984, 0.983.
- 결정: 기본 모델은 haiku 유지(.env CLAUDE_MODEL_WORK=haiku). 정확도가 낮은 작업에만 CLAUDE_MODEL_WORK=claude-sonnet-5-5를 환경변수로 지정. 키는 사용자 확인(새 키, 이름 jsangho-key).
- 주의: 채점 세트는 제가 작성했고 일부 정답은 기준에 맞춰 고쳤다. v7 규칙은 hard120·new110에서 나온 오류를 보고 만들었으므로 새 세트(fresh60b, fresh64, verify65 일부)로만 판단. 소넷 실행 간 편차는 미측정.
- 해결: CLAUDE.md의 'llm_W1_work에 CLAUDE_MODEL_WORK=claude-sonnet-5-5가 설정되어 있다' 문구를 '기본 haiku(.env), 정확도가 낮은 작업만 환경변수로 소넷'으로 고쳤다.
- 다음 할 일: 채점(scoring) 세트 고도화 여부 결정, 소넷 실행 편차 측정, CLAUDE.md 문구 정리.

## 2026-11-25 (clt-100 제외 후 187건 재실행, 분류 파서 부정문 버그 수정)
- clt-100 제외 후 187건 Haiku 재실행(run 20261125-101253): 정확도 0.9947 (186/187). 틀린 1건 clt-124.
- 원인: clt-124 응답은 '공연입니다'로 맞았는데, 파서가 '판매 유형으로 보지 않았습니다'의 부정 표현을 결론으로 잡아 판매로 집계. 모델 오류가 아니라 파서 오류.
- 수정: eval_cls.py parse_label에 부정 가드 추가(매치 뒤 같은 문장에 '않'·'아니'가 있으면 결론으로 보지 않음). 저장된 응답으로 재채점(API 없음).
- 재채점 결과: 101253(187건) 1.000 (187/187), 101109(188건) 0.9947 (clt-100 미분류 유지), 100610(187건) 1.000.
- 주의: 이전에 쓴 분류 실행 결과 중 부정 문장이 포함된 것은 과소평가됐을 수 있다. 필요 시 전체 재채점.

## 2026-11-25 (채점 평가셋 AI 검토: 사람 검토 대신 제 검토로 진행)
- 사용자 결정: 사람 검토는 혼자 작업이라 없음 → AI 검토 결과로 넘어감.
- 방법: Sonnet 5.5가 승인된 v5 루브릭(llm_scoring_plan_v5.SYSTEM_PROMPT)으로 200건 판정(`gen/judge_score_sonnet.py`). 정답·Haiku 예측(20261124-142302)·Sonnet 판정의 과반수 적용.
- 결과: 파싱 실패 0건(출력 한도 3000으로 재실행). 운영위험 200/200, 계획완성도 199/200 정답과 일치. 과반수는 200건 모두 정답과 같음 → 정답 변경 없음.
- 불일치 1건 sc-t195: 장소·인원·예산 미정, 확인 항목 4개(목적, 일시, 장비, 주최) → 루브릭상 1점. 정답 1 유지, Sonnet 2는 오판.
- 주의: 정답과 루브릭을 같은 계열(Claude)이 검토했으므로 독립 검증이 아니다. 사용자 결정에 따른 AI 검토로 기록.

## 2026-11-25 (분류 188건 Haiku 재실행)
- 결과(run 20261125-101109): 정확도 0.9947 (187/188), macro F1 0.9974. 미분류 1건 clt-100(정답 공연).
- 원인: clt-100 질문이 직원 참여 순서인지 전문 팀 무대인지 묻는 문의라 유형이 불명확. 모델이 '판단 어려움'으로 미분류. 187건 실행(20261125-100610)에서는 같은 문항이 맞았다(모델 응답이 실행마다 달라짐).
- 결정: 사용자 지시로 clt-100 제외(188→187). 규칙 3 적용. 백업은 스크래치패드.

## 2026-11-25 (검토 목록 과반수 확정, clt-143 복원)
- 과반수 기준: 현재 정답·모델 예측(Haiku)·Sonnet 판정 중 2개 이상 일치한 값을 '검토 결과'에 기록(사용자 의견으로 적용). 60건 전부 과반수 = 현재 정답.
- 정정: 검토 목록의 '제안' 열이 정답을 그대로 복사한 값이었음. Sonnet 판정으로 교체.
- clt-143: Sonnet은 판정불가였으나 정답·모델 예측 모두 공연이라 과반수 공연 → 사용자 의견에 따라 평가셋에 복원(188건). 이전 제외는 취소. 백업은 스크래치패드.
- 주의: 분류 187건 실행(20261125-100610)은 clt-143 제외 상태의 결과다. 188건 기준 재실행은 필요 시 진행.

## 2026-11-25 (extract_gen200 조사 수정)
- 'N장가 필요' 12건을 'N장이 필요'로 수정(extract_gen200.jsonl). 수정 후 '장가' 0건. 원본은 스크래치패드 백업.
- 이 세트를 쓴 기존 실행 점수는 재실행 전까지 이전 질문 문구 기준이다.

## 2026-11-25 (남은 항목 처리: 재채점 확대, 분류 187건 재실행)
- extract_eval 실행 8개 재채점(API 없음). ext-091 외 정답 차이는 없음(확인). 점수 변화는 채점 규칙 차이 때문: baseline 0.7975→0.9725, v2 0.8425→0.9750, 나머지 소폭.
- 분류 187건 Haiku 재실행(run 20261125-100610): 정확도 1.000, macro F1 1.000 (공연 64, 체험 70, 판매 53).
- 검토 목록에 AI 판정 결과 표시(사람 검토 칸은 비워 둠).
- 남은 것: 사람 검토 결과 입력, extract_gen200.jsonl의 '장가' 문구(범위 밖이라 미수정), 채점 평가셋 독립 검토.

## 2026-11-25 (ext-091 재채점: 재채점이 현재 정답을 읽도록 수정)
- 원인: `eval_extract.py --rescore`가 정답을 데이터 파일이 아니라 실행 당시 저장값에서 읽어서, 정답을 고쳐도 점수가 바뀌지 않았다.
- 수정: `rescore_run`이 `--data`의 현재 answer를 정답으로 쓰도록 변경(저장값은 대체됨). 기본값은 extract_eval.jsonl.
- 결과: 20261124-111541_v4-139 재채점 필드 정확도 0.9820 → 0.9802, strict F1 0.9816 → 0.9799 (ext-091 장비 '무대' 응답이 '없음' 정답과 불일치로 집계).
- 다음 할 일: extract_eval 세트를 쓴 다른 실행들도 같은 방식으로 재채점할지 결정. 분류 세트 187건 재실행 여부 결정.

## 2026-11-25 (AI 판정으로 분류 검토 확정 + 추출 수정)
- 분류 판정: Sonnet 5.5가 라벨 규칙으로 expert 60건 + clt-091을 판정(`gen/judge_cls_sonnet.py`). 60건 현재 정답과 일치. clt-143은 판정불가(규칙 2로 하나를 고를 수 없음) → 규칙 3에 따라 cls_tiered200.jsonl에서 제외(188→187). 원본은 스크래치패드 백업. AI 판정이며 사람 검토가 아니다.
- 추출 수정: 질문 문구 '장가 필요' 18건을 '장이 필요'로 수정(extract_tiered200.jsonl). 수정 후 Haiku 재실행(20261125-095858): 필드 정확도 0.9925, 장비 0.97로 수정 전과 동일.
- 무대 기준: 무대 설치는 업체 서비스 비용이므로 장비가 아니다. extract_eval.jsonl의 ext-091 장비 '무대' → '없음'. ext-134, ho-30은 이미 '없음'.
- 다음 할 일: ext-091 변경을 반영한 평가 재계산(재채점, API 없음). 분류 세트 187건으로 Haiku 재실행 여부 결정.

## 2026-11-25 (llm_W1_work 추출 Sonnet 비교)
- 한 일: `eval_extract.py --module llm_extract_v4`를 Sonnet 5.5로 실행(run 20261125-095335, 환경변수 CLAUDE_MODEL_WORK로만 지정, .env는 Haiku 유지).
- 결과(같은 채점 기준): Haiku(보정 후 재채점) 필드 정확도 0.9925, 장비 0.97, strict F1 0.9917 / Sonnet 필드 정확도 0.9912, 장비 0.965, strict F1 0.9903. 차이 0.001 수준으로 Sonnet이 나은 근거 없음.
- 결정: 추출도 Haiku 유지. 분류·추출·채점 모두 Haiku. Sonnet은 llm_W1_work에서 쓰지 않는다.
- 다음 할 일: 남은 사용자 결정 항목(검토 결과, 조사 오류 수정 여부, 무대 설치 비용 기준)과 clt-091 검토.

## 2026-11-25 (llm_W1_work 모델을 Haiku로 복귀)
- 결정: 정확도 기준으로 작업별 모델 선택. 분류 Haiku 188/188 vs Sonnet 187/188 → Haiku. 추출 필드 0.993, 채점 1.000(순환) → 정확도 낮은 작업 없음 → Haiku. `.env`의 `CLAUDE_MODEL_WORK`를 claude-haiku-5-5로 설정.
- 다음 할 일: 작업별 모델 분기는 측정으로 정확도가 낮은 작업이 확인될 때 추가. 추출 Sonnet 비교가 필요하면 별도 실험으로 승인 요청.

## 2026-11-25 (llm_W1_work 분류를 Sonnet 5.5로 평가)
- 한 일: `eval_cls.py --module llm_cls_v2 --data cls_tiered200.jsonl`을 Sonnet 5.5로 실행(run 20261125-094845). 정확도 0.9947 (187/188), macro F1 0.9945. 같은 188문항에서 Haiku 기준 실행(20261124-142302)은 188/188.
- 결과: 두 모델 모두 이 세트에서 포화 상태다. Sonnet의 유일한 오답 clt-091(푸드트럭 원두 시연·시음 + 500g 결제 코너, 정답 판매)은 혼합 문항이라 정답이 애매할 수 있다. 분류 세트에서는 Sonnet이 나은 근거가 없다.
- 다음 할 일: llm_W1_work 모델을 Haiku로 되돌릴지, 분류만 Haiku로 두고 Sonnet은 추출·채점 쪽에만 쓸지 결정. clt-091은 검토 목록에 추가 필요.

## 2026-11-25 (과제 폴더를 공용 키에서 분리)
- 한 일: `llm_W1_assignment/common/llm.py`가 `CLAUDE_API_KEY` 대신 `CLAUDE_API_KEY_ASSIGNMENT`만 읽도록 변경. 이 변수가 없으면 실행을 멈춘다(확인함). 과제는 지금 이 API 키를 쓰지 않는다.
- 결정: 과제용 키는 사용자가 따로 발급해 `.env`에 `CLAUDE_API_KEY_ASSIGNMENT`로 넣을 때까지 과제 실행 불가. llm_W1_work는 공용 `CLAUDE_API_KEY`(Sonnet 5.5) 사용.
- 다음 할 일: 과제용 키 준비 여부 확인 후 HelpSteer2 등 과제 작업 재개.

## 2026-11-25 (llm_W1_work 모델을 Sonnet 5.5로 설정)
- 한 일: llm_W1_work의 모델 상수 17곳을 `.env`의 `CLAUDE_MODEL_WORK`로 읽도록 변경(미지정 시 haiku). `.env`에 `CLAUDE_MODEL_WORK=claude-sonnet-5-5` 추가. 과제(`llm_W1_assignment`)는 `CLAUDE_MODEL` 미지정으로 haiku 유지.
- 결정: 사용자 지시에 따라 llm_W1_work에만 Sonnet 5.5 사용. 토큰 잔액이 시작 시점 절반 이하가 되면 알림 요청(잔액은 제가 조회할 수 없어 사용자 확인 필요).
- 예산 기준(2026-11-25 설정 화면 확인): 월간 API 크레딧 US$100, 다음 크레딧 2026-12-25. 잔액은 화면에 없음. 기준: 사용액 $50 도달 시 알림(잔액 절반 이하, 크레딧 미사용 가정). 같은 조직 키를 쓰는 모든 작업이 차감됨.
- 사용량 스냅샷(2026-11-24 11:57 UTC, Console 사용량 최근 30일): 토큰 0. 새 키로 한 번 한 검증 호출이 아직 안 보임. 몇 시간 뒤에도 0이면 키가 다른 조직/워크스페이스 소속일 수 있어 확인 필요.
- 결제 화면 확인(2026-11-25): 프로모션 크레딧 "API credit (Max)" 잔액 US$99.99 / 100.00, 만료 2026-12-27 09:00 GMT+9. 유료 크레딧 잔액 US$0.00. 프로모션 소진 후 사용분은 월별 청구서로 결제됨. 같은 조직 키라서 새 키 사용이 이 크레딧에서 차감되는 것으로 보임.
- 알림 기준 갱신: 잔여 $50 이하(사용 $50)에 알림.
- 다음 할 일: llm_W1_work 첫 Sonnet 실행 후 실제 사용액 확인, 만료 전 소진 계획 세우기.

## 2026-11-25 (분류 검토 목록 재생성: AI 제안 추가, 정답 미확정)
- 한 일: 검토 목록을 현재 평가셋(188문항) 기준으로 다시 만들었다. 이전 목록은 이전 실행(192문항)에서 왔고 2026-11-24 제외 4문항이 섞여 있었다. 대상은 expert 60건, hard 오답 0건. 각 문항에 AI 제안(라벨 규칙 적용)을 달고 애매 4건(clt-135, 146, 160, 168)을 표시.
- 결정: AI 제안은 정답으로 확정하지 않는다. 평가 모델과 같은 계열(haiku-5-5)이 정답을 만들면 평가가 순환하므로 사람 검토가 필요하다. 정답 변경 반영은 사람 결과 수신 후.
- 다음 할 일: 사람 검토 결과 입력 → 반영 → 분류 재평가 (API 호출 필요, 승인 후).

## 2026-11-25 (프로젝트 잔여 항목 정리: 분류 검토 목록 생성, 결정 항목 정리)
- 한 일: 분류 최신 실행(20261124-142302)에서 hard 오답 4건과 expert 61건을 모은 검토 목록 `llm_W1_work/eval/review_cls_hard_expert.md` 작성. 추출 조사 오류 18건과 무대 장비 기준 3건을 결정 항목으로 정리.
- 결정: 검토와 조사 오류·무대 기준은 사람 판단이 필요해 보류. 범위는 STATE [프로젝트] 잔여 항목만.
- 다음 할 일: 분류 검토 결과 입력, 조사 오류 수정 여부와 무대 기준 결정.

## 2026-11-25 (Few-NERD 종료: test exact F1 0.621, 다음은 HelpSteer2)
- 한 일: 최종 설정 v5로 test 200 1회 실행. exact F1 0.621 (P 0.595, R 0.650), 경계만 F1 0.813, 유형 정확도(경계 일치 시) 0.764. API 오류 1건(empty response, 재시도 후 실패)은 빈 예측으로 채점됨.
- 결정: 0.90 달성 불가로 판단하고 과제 종료. 목표·평가 기준은 바꾸지 않고 기록만 남김. 기준 점수: dev 0.685, 대분류 exact dev 0.779.
- 다음 할 일: HelpSteer2 착수 (명세 확인 먼저). Few-NERD 재개가 필요하면 STATE 실행 방법과 results/fewner/ 파일을 사용.

## 2026-11-25 (Few-NERD v5: 유형별 train 용어집 추가, dev exact F1 0.685)
- 한 일: `type_glossary()`(train 유형별 자주 나온 개체 표면형 6개) 추가, `run_fewner.py --prompt v5` = v4 + 용어집. dev 200: v5 0.685 (v4 0.674).
- 결정: v5 채택. 개선 폭이 노이즈 범위라 프롬프트 개선은 수확 체감으로 보고 중단 검토.
- 다음 할 일: STATE.md 다음 할 일 0번 결정 대기.
- 기각: train 표면형 빈도로 유형 덮어쓰기(후처리) → dev에서 최고 0.681로 하락. 대분류 exact F1 0.779.
- 참고: Papers with Code의 Few-NERD(SUP) BERT-Tagger F1 67.13 (https://paperswithcode.com/paper/few-nerd-a-few-shot-named-entity-recognition).

## 2026-11-25 (Few-NERD v4: 문항별 검색 few-shot, dev exact F1 0.674)
- 한 일: `fewner/retrieve_fewshot.py` 추가 (train 개체 표면형 색인, 문항마다 겹치는 예시 k개 검색). `run_fewner.py`에 `--prompt v4`, `--k` 추가. dev 200 실행: v4(k=8) exact F1 0.674 (v3 0.657), v4(k=16) 0.671.
- 결정: k=8 채택 (k=16은 개선 없음). 0.90 목표는 프롬프트 개선만으로는 도달 어려움으로 판단. 평가 기준 변경은 사용자 결정 대기.
- 다음 할 일: 0.90 달성 방법 결정 (STATE.md 다음 할 일 0번). test는 마지막 1회만.

## 2026-11-24 (추천안 적용: 제안서 채팅 입력 유지, 장소·날짜 예약 조회 항상 수행)
- **한 일:** 행사 추출에 장소 항목을 추가. 장소와 날짜가 모두 있으면 모델이 도구를 부르지 않아도 예약 조회를 실행하고 결과를 조회 기록과 도구 호출 목록에 남김. 날짜는 'N월 N일'을 2026년 날짜로 변환.
- **결정:** 제안서는 채팅 입력으로 받는다. 양식은 만들지 않는다. 조건 검사의 장소 예약은 모델 호출 여부와 무관하게 실행한다.
- **확인:** 대강당 12월 5일(예약 불가, 인원 초과 위반), 야외 광장 12월 12일(예약 불가 위반), 날짜 없는 6월 소극장(예약 조회 안 함) 동작 확인.
- **다음 할 일:** 브라우저에서 행사 제안 화면 직접 확인.

## 2026-11-24 (장소별 제안 보기)
- **한 일:** `/event/venues` 페이지를 추가했습니다. 장소마다 수용 인원, 예약된 날짜, 들어온 제안을 날짜순으로 보여 줍니다. 제안 날짜가 예약된 날과 같으면 "예약 중복", 같은 날 같은 장소에 두 건 이상이면 "같은 날 겹침"으로 표시합니다. 추출된 장소가 없는 제안은 "장소 미정"에 모읍니다. `/api/calendar` 응답에 장소 정보(`venues`)를 함께 넣었습니다.
- **확인:** API가 장소 정보와 제안 목록을 돌려주는 것을 확인했습니다. 화면 배치와 클릭은 브라우저에서 확인이 필요합니다.

## 2026-11-24 (부가세와 할인)
- **한 일:** 부가세율을 `data/settings.json`에 두고 자원 관리 화면의 "견적 설정"에서 바꿉니다. 기본값은 10%입니다. 제안마다 할인율(%)을 넣을 수 있고, 할인율 변경은 이력에 남습니다. 견적은 소계 − 할인 = 공급가액, 공급가액 + 부가세 = 합계로 계산합니다. 상세 화면의 견적 표와 엑셀 파일에 소계, 할인, 공급가액, 부가세, 합계를 모두 넣었습니다. 이전 DB에는 할인 칸을 자동으로 추가합니다.
- **확인:** 임시 DB에서 소계 1,540,000원, 할인 10% → 공급가액 1,386,000원, 부가세 138,600원, 합계 1,524,600원을 확인했습니다. 할인율 120은 400, 부가세율 150은 400입니다. 실제 제안 2번의 합계는 할인 없이 1,694,000원(부가세 포함)입니다.

## 2026-11-24 (자원 관리를 표로 정리)
- **한 일:** 장소와 장비의 추가 입력 칸을 각 표의 맨 아래 행으로 옮겼습니다. 입력 칸과 추가 버튼은 기존 번호를 그대로 써서 동작은 같습니다. 부가세 설정도 표 한 줄로 바꿨습니다. 단가가 예시 값이면 금액 옆에 "예시" 표시를 붙였습니다.
- **확인:** 스크립트 문법을 통과했고, 페이지가 200으로 응답합니다. 표 모양은 브라우저에서 확인이 필요합니다.

## 2026-11-24 (할 일 목록을 표로)
- **한 일:** 할 일과 담당자 화면의 목록을 표로 바꿨습니다. 열은 완료 체크, 할 일, 제안(링크), 기한(지난 기한은 빨간 칩), 담당 선택입니다. 체크와 담당 변경 동작은 그대로입니다.
- **확인:** 스크립트 문법을 통과했고, 페이지가 200으로 응답합니다. 표 모양은 브라우저에서 확인이 필요합니다.

## 2026-11-24 (메인 목록을 표로)
- **한 일:** 메인 화면의 최근 제안 목록을 표로 바꿨습니다. 열은 제안, 상태, 분류, 고객, 담당, 접수 날짜입니다. 상태는 칩으로 표시하고(확정은 진한 색, 보류와 반려는 주의 색), 제안 내용을 누르면 상세 화면으로 갑니다.
- **확인:** 스크립트 문법을 통과했고, 페이지가 200으로 응답합니다. 표 모양은 브라우저에서 확인이 필요합니다.

## 2026-11-24 (자동 테스트 추가)
- **한 일:** `it_web/tests/test_core.py`를 추가했습니다. LLM을 부르지 않고, 임시 경로의 DB와 데이터 파일을 써서 핵심 규칙 13개를 검사합니다. 상태 흐름과 이력, 확정 조건, 장소와 장비 이중 예약 거부, 사내 예약 차단, 견적 계산(부가세, 할인), 등록되지 않은 장비, 고객 이름 유일성과 소유자 제한, 체크리스트 조건, 자원 입력 검사, 예시 단가 표시, 삭제 권한, 데모 초기화를 확인합니다.
- **실행:** `venv/bin/python it_web/tests/test_core.py`. 모든 검사가 통과하면 "모두 통과"를 출력합니다.
- **확인:** 13개 모두 통과했고, 실제 데이터 파일(`events_db.json`, `settings.json`)은 바뀌지 않았습니다. 테스트 로그인이 실제 세션 파일에 남던 문제도 고쳤습니다.

## 2026-11-24 (검색과 필터)
- **한 일:** 메인 화면 최근 제안 목록에 상태, 분류, 고객 필터와 필터 지우기, 건수 표시, "더 보기"를 넣었습니다. 검색은 제안 내용과 담당자 이름을 봅니다. `/api/proposals`는 `label`, `customer_id` 조건을 받습니다. 제안 응답에 `customer_id`를 추가했습니다.
- **확인:** API 조건별 건수를 확인했습니다. 화면 동작은 브라우저에서 확인이 필요합니다.

## 2026-11-24 (제안 복제)
- **한 일:** 제안 상세 화면에 "이 제안 복제" 버튼을 넣었습니다. 누르면 메인 화면 입력창에 같은 문장이 채워지고, 날짜나 장소를 고쳐서 새 제안으로 보낼 수 있습니다. 복제는 기록을 만들지 않고 문장만 가져옵니다. 예약, 체크리스트, 고객 연결은 복사하지 않습니다.
- **확인:** 복제 주소가 200으로 열립니다. 입력창 채우기와 안내 문구는 브라우저에서 확인이 필요합니다.

## 2026-11-24 (보고서 엑셀)
- **한 일:** `GET /api/report.xlsx`를 추가했습니다. 시트 네 장으로 제안(번호, 상태, 분류, 담당자, 고객, 장소, 일정, 접수 시각, 내용), 장소 예약, 장비 예약, 미완료 할 일을 담습니다. 대시보드에 "보고서 엑셀 내려받기" 버튼을 넣었습니다.
- **확인:** 시트 네 장과 행 수를 파일에서 읽어 확인했고, 토큰 없음(401)을 확인했습니다. 버튼 다운로드는 브라우저에서 확인이 필요합니다.

## 2026-11-24 (데모 초기화 버튼)
- **한 일:** 대시보드 하단에 "데모 초기화"를 넣었습니다. 확인 칸에 "초기화"를 입력해야 실행됩니다. 실행하면 현재 DB와 자원 파일을 `data/backup/`에 시각별로 복사해 두고, 제안, 예약, 고객, 할 일, 담당자 기록을 모두 지웁니다. 장소, 장비 목록과 단가는 `data/seed/events_db.json`(지금 예시 상태의 스냅샷)으로 되돌리고, 부가세는 10%로 되돌립니다. 예시 제안과 고객은 되돌리지 않습니다(처음부터 빈 상태).
- **확인:** 임시 경로에서 잘못된 확인 문구 거부(400), 초기화 후 제안과 고객 0건, 단가와 부가세 복원, 백업 두 개 생성, 토큰 없음(401)을 확인했습니다. 실제 데이터는 테스트하지 않았습니다.

## 2026-11-24 (대시보드)
- **한 일:** `GET /api/dashboard`와 `/event/dashboard`를 추가했습니다. 전체와 이번 달 제안 수, 상태별 개수, 확정률(반려 제외), 확인 필요 건수, 할 일 수와 지연 건수, 확정 제안의 예상 합계(부가세 포함), 앞으로의 확정 예약과 사내 예약, 장소별 막힌 날, 장비별 확정 예약 수량을 보여 줍니다. 예상 합계에 예시 단가가 쓰였으면 안내를 붙입니다. 메인 메뉴에 "대시보드"를 넣었습니다.
- **확인:** 현재 데이터로 계산 결과를 API에서 확인했고, 페이지가 200으로 응답합니다. 화면 배치는 브라우저에서 확인이 필요합니다.

## 2026-11-24 (청구서 초안)
- **한 일:** `GET /api/proposals/{id}/invoice`와 `/event/invoice?id=N` 화면을 추가했습니다. 확정된 제안만 만들 수 있습니다. 청구 번호는 INV-발행일-제안 번호 형식이고, 청구처(고객 기록), 행사 정보, 청구 내역, 할인과 부가세를 포함한 금액을 담습니다. 입금 기한, 계좌, 공급자 정보는 빈칸입니다. 예시 단가면 경고를 표시합니다. 검토 분석 화면에 "청구서 보기" 링크를 넣었습니다.
- **확인:** 임시 DB에서 미확정 거부(400), 확정 후 청구 번호와 고객과 장소, 금액 341,000원(예시 단가), 페이지 200, 토큰 없음(401)을 확인했습니다. 인쇄 모양은 브라우저에서 확인이 필요합니다.

## 2026-11-24 (현장 체크리스트와 담당 배정)
- **한 일:** 확정된 제안에 기본 준비 항목 6개를 만듭니다(예약 확인, 장비 수량 대조, 점검, 동선, 참가자 안내, 종료 후 반납과 정산). 기한은 행사 날짜입니다. 항목마다 담당자를 고르고 완료를 체크하며, 항목을 추가하거나 지울 수 있습니다. 담당자 명단은 `staff` 테이블에서 관리하고, 명단에서 빼도 이미 배정된 이름은 남습니다. 할 일 화면 `/event/tasks`에서 확정 제안의 미완료 항목을 기한 순으로 보고, 지난 기한은 빨간색으로 표시합니다. 제안 상세 화면에도 체크리스트를 넣었습니다.
- **확인:** 임시 DB에서 미확정 제안은 빈 목록, 확정 후 기본 6개와 기한, 담당자 추가와 중복 거부(409), 배정, 완료, 미완료 목록, 항목 추가, 담당자 빼기, 토큰 없음(401)을 확인했습니다. 화면은 브라우저에서 확인이 필요합니다.
- **남은 것:** 청구서(인보이스)는 아직 없습니다.

## 2026-11-24 (계약서 초안)
- **한 일:** `GET /api/proposals/{id}/contract`와 `/event/contract?id=N` 화면을 추가했습니다. 확정된 제안만 만들 수 있습니다. 주최 정보(고객 기록), 행사 개요(장소, 일시, 인원, 장비), 계약 금액(할인과 부가세 포함), 서명란을 담습니다. 대금 지급 조건, 계좌, 취소 규정, 대행사 명칭과 담당자는 빈칸(입력 필요)으로 두고, 법적 검토가 필요하다고 적었습니다. 예시 단가면 상단에 경고를 표시합니다. 인쇄 또는 PDF 저장 버튼으로 받습니다. 검토 분석 화면에 "계약서 보기" 링크를 넣었습니다.
- **확인:** 임시 DB에서 미확정 제안 거부(400), 확정 후 주최와 장소와 장비 반영, 금액 341,000원(예시 단가) 계산, 토큰 없음(401)을 확인했습니다. 화면과 인쇄는 브라우저에서 확인이 필요합니다.

## 2026-11-24 (예시 단가 표시와 회신 문안 초안)
- **한 일:** 기존 단가 값에 예시 표시(`price_is_sample`)를 붙였습니다. 견적 화면과 엑셀에 "예시 단가 사용 중" 경고를 표시합니다. 자원 관리에서 단가를 바꾸면 예시 표시가 사라지고, 새로 추가한 항목은 처음부터 실제 입력으로 봅니다. 회신 문안 초안 `POST /api/proposals/{id}/reply`를 추가했습니다. 제안, 고객, 조건 검사, 견적을 바탕으로 `claude-haiku-5-5`가 답장 초안을 만듭니다. 예시 단가면 금액을 쓰지 않고, 위반이 있으면 다른 날짜를 상의하자고 씁니다. 메일은 보내지 않고 상세 화면의 "회신 문안 초안"에서 복사해 고쳐 씁니다.
- **확인:** 제안 4번 견적이 예시 단가로 표시되고, 회신 초안이 위반 사실과 대안 제안을 담고 금액은 쓰지 않는 것을 확인했습니다. 화면은 브라우저에서 확인이 필요합니다.

## 2026-11-24 (예시 고객과 제안 추가)
- **한 일:** 가상의 고객 4곳(해솔문화재단, 푸른숲 생활체육회, 달빛 도서관 협의회, 한빛 기계공업)을 등록하고, 각 고객에 맞는 제안 5건(제안 4~8번)을 같은 분석 흐름으로 넣어 고객에 연결했습니다. 고객 이름, 연락처, 이메일은 모두 예시이며 실제 기관과 무관합니다. 연락처는 010-5555-xxxx 형식입니다.
- **결과:** 제안 4번(해솔문화재단, 12월 10일 전시홀)은 사내 예약과 겹쳐서 위반으로 나옵니다. 제안 8번(한빛 기계공업, 세미나)은 분류가 "판단 어려움"으로 나옵니다. 공연, 체험, 판매 어디에도 속하지 않는 예약·준비 문의로 보기 때문입니다.
- **주의:** 실제 DB에 들어간 예시 데이터입니다. 필요 없으면 제안 상세 화면에서 삭제하고, 고객 정보는 고객 화면에서 바로잡을 수 있습니다.

## 2026-11-24 (고객 관리)
- **한 일:** 고객(주최사) 테이블과 API를 추가했습니다. 고객은 이름, 연락처, 이메일, 메모를 가지며 이름은 사용자 안에서 유일합니다. 제안 상세 화면에서 고객을 연결하거나 해제할 수 있고, 연결은 이력에 남습니다. `/event/customers`에서 고객 목록(제안 수, 확정 수, 최근 활동)을 보고, 고객을 눌러 정보를 고치고 연결된 제안을 봅니다. 이전 DB에는 `customer_id` 칸을 자동으로 추가합니다.
- **확인:** 임시 DB에서 등록, 같은 이름 거부(409), 빈 이름 거부(400), 연결, 없는 고객 연결 거부(400), 수정, 목록 집계, 다른 사용자 접근 차단(404), 연결 해제, 토큰 없음(401)을 확인했습니다. 화면은 브라우저에서 확인이 필요합니다.

## 2026-11-24 (예시 장소와 장비 추가 2차)
- **한 일:** 사용자 1에 장소 3곳(세미나실 B, 전시홀, 야외 잔디마당)과 장비 5종(마이크 스탠드, 무대 바닥 패널, 발전기, LED 스크린, 케이블 릴)을 추가했습니다. 사용자 2에는 장소 1곳(강의실 B)과 장비 2종(화이트보드, 프로젝터 스크린)을 추가했습니다. 단가와 메모는 모두 예시 값이며 메모에 "예시 데이터"라고 적었습니다. 전시홀 12월 10일과 야외 잔디마당 12월 24일에 사내 예약을 넣었습니다.
- **확인:** 서버가 사용자 1은 장소 10곳과 장비 14종, 사용자 2는 장소 3곳과 장비 5종을 돌려줍니다.

## 2026-11-24 (예시 장소와 장비 추가)
- **한 일:** 사용자 1의 예시 데이터에 장소 3곳(다목적홀, 옥상 정원, 야외 무대)과 장비 4종(블루투스 스피커, 행사용 텐트, 의자, 테이블)을 추가했습니다. 단가와 메모는 모두 예시 값이며 메모에 "예시 데이터"라고 적었습니다. 옥상 정원은 12월 19일 사내 예약을 넣었습니다.
- **확인:** 서버가 장소 7곳, 장비 9종을 돌려줍니다.

## 2026-11-24 (달력에 예약 표시)
- **한 일:** 일정과 장비의 달력에 확정 예약을 검은 띠("예약 · 장소")로, 사내 예약을 점선("사내 예약 · 장소")으로 표시합니다. 띠를 누르면 해당 제안으로 갑니다.
- **확인:** 페이지가 200으로 응답하고 새 표시 요소가 들어 있습니다. 실제 표시는 브라우저에서 확인이 필요합니다.

## 2026-11-24 (제안서 파일 업로드)
- **한 일:** 메인 화면에 "제안서 파일 올리기"를 넣었습니다. `POST /api/proposals/upload`는 파일에서 글자를 뽑아(`proposal_files.py`) 채팅과 같은 흐름으로 분석하고 제안으로 저장합니다. 지원 형식은 txt, md, csv, xlsx, 글자가 있는 pdf입니다. 파일 5MB 이하, 뽑은 글자는 6,000자까지 씁니다. 파일 출처는 이력에 남깁니다. HWP, DOCX, 스캔 PDF는 지원하지 않고 이유를 알립니다. PDF 읽기를 위해 `pypdf`를 venv에 설치했습니다.
- **확인:** 임시 DB에서 txt 제안 업로드(분류 체험, 이력에 파일명), 지원하지 않는 형식(400), 토큰 없음(401)을 확인했습니다. 손상된 PDF는 안내 문구로 바뀌도록 고쳤습니다. 화면은 브라우저에서 확인이 필요합니다.

## 2026-11-24 (견적 엑셀 내보내기)
- **한 일:** `GET /api/proposals/{id}/quote.xlsx`를 추가했습니다. 견적 초안의 장소, 장비 줄, 단가, 금액, 합계와 확인 필요 항목을 엑셀로 만듭니다. 파일 첫 줄에 부가세와 할인이 빠졌고 단가는 자원 관리 입력값이라 발송 전에 확인하라는 문구를 넣었습니다. 제안 상세 화면의 견적 초안 옆에 "견적 엑셀 내려받기" 버튼이 있습니다.
- **확인:** 제안 2번 파일을 열어 줄, 단가, 합계 1,540,000원을 읽었습니다. 토큰 없음(401). 버튼 다운로드는 브라우저에서 확인이 필요합니다.

## 2026-11-24 (임의 예시 단가 입력)
- **한 일:** `events_db.json`의 장소 대관료(원/일)와 장비 대여료(원/개/일)에 임의 예시 단가를 넣었습니다. 실제 단가가 아니며, 견적 흐름을 확인하기 위한 값입니다. 사용자 1: 대강당 1,500,000, 야외 광장 1,000,000, 소극장 300,000, 실내 체육관 800,000, 무선 마이크 5,000, 음향 믹서 30,000, 빔프로젝터 20,000, VR 기기 15,000, 무대 조명 세트 80,000. 사용자 2: 세미나실 A 150,000, 대회의실 200,000, 노트북 3,000, 빔프로젝터 20,000, 무선 마이크 5,000. 입력 전 원본은 scratchpad의 `events_db.before_prices.json`에 있습니다.
- **주의:** 실제 단가로 쓰기 전에 자원 관리 화면에서 교체해야 합니다.

## 2026-11-24 (견적 초안)
- **한 일:** 장소에 대관료(원/일), 장비에 대여료(원/개/일)를 넣는 칸을 자원 관리에 추가했습니다. `GET /api/proposals/{id}/quote`는 제안의 장소 대관료와 장비 대여료를 곱해 초안을 만듭니다. 단가가 없거나 등록되지 않은 장비는 금액을 비우고 목록에 적습니다. 제안 상세 화면에 "견적 초안" 표를 넣었습니다.
- **제약:** 단가는 아직 비어 있습니다. 실제 단가를 자원 관리에 입력해야 금액이 계산됩니다. 부가세와 할인은 넣지 않았고, 확정 금액이 아닌 초안입니다. 엑셀 내보내기는 아직 없습니다.
- **확인:** 임시 데이터로 금액 계산(대관 300,000원 + 마이크 4개 × 5,000원 = 320,000원), 단가 없음, 등록되지 않은 장비, 토큰 없음(401)을 확인했습니다. 화면은 브라우저에서 확인이 필요합니다.

## 2026-11-24 (자원 관리 화면)
- **한 일:** `/event/resources` 화면과 `/api/resources` API를 추가했습니다. 장소의 수용 인원, 사내 예약 날짜, 메모와 장비의 보유, 사용 가능 수량, 메모를 고치고, 장소와 장비를 추가할 수 있습니다. 저장하면 `events_db.json`에 바로 기록합니다. 날짜는 실제 날짜인지, 사용 가능 수량이 보유를 넘지 않는지 검사합니다. 삭제는 하지 않습니다. 이미 예약된 항목을 지우면 기록이 어긋나기 때문입니다. 메인 화면 왼쪽 메뉴에 "자원 관리"를 넣었습니다.
- **확인:** 임시 파일에서 날짜 형식 오류(400), 수량 관계 오류(400), 수정 저장, 중복 이름(409), 없는 항목(404), 토큰 없음(401)을 확인했습니다. 실제 데이터 파일은 바뀌지 않았습니다. 화면은 브라우저에서 확인이 필요합니다.
- **남은 것:** 단가 칸은 아직 없습니다. 견적을 만들 때 추가합니다.

## 2026-11-24 (확인 필요 대기열)
- **한 일:** `GET /api/queue`를 추가했습니다. 확정, 반려가 아니면서 판정에 위반이나 부족이 있는 제안을 위반 먼저 모아 돌려줍니다. 메인 화면 오른쪽 칸에 "확인 필요 N건"을 넣고, 항목마다 위반 또는 부족 내용을 보여 줍니다.
- **확인:** 제안 2번(대강당 12월 5일, 사내 예약과 겹침)이 위반으로 대기열에 들어오고, 토큰 없음은 401입니다. 화면 배치는 브라우저에서 확인이 필요합니다.

## 2026-11-24 (장비 재고 예약 장부)
- **한 일:** 확정된 제안의 장비 수량을 날짜별로 `equipment_bookings`에 기록합니다. 날짜별 남은 수량은 사용 가능 재고에서 다른 확정 제안이 잡은 수량을 뺀 값입니다. 확정할 때 남은 수량이 부족하면 확정하지 않고 "남은 수량 N개"를 알립니다. 확정을 풀거나 삭제하면 장비 예약도 지웁니다. 장비 재고 조회는 제안 날짜를 기준으로 남은 수량을 답하고, 조건 검사도 그 값을 씁니다. 장비 탭은 확정 예약과 남은 수량을 날짜별로 보여 줍니다.
- **제약:** 등록되지 않은 장비는 재고가 없어서 예약하지 않습니다. 수량이 없는 요청은 1개로 셉니다. 보유 수량 자체의 변경(수리, 추가 구매)은 아직 화면에서 고칠 수 없습니다.
- **확인:** 임시 DB에서 4개 확정, 남은 1개에 2개 요청 거부(409), 조회 도구가 남은 1개를 답함, 확정 해제 후에도 다른 제안 수량이 유지됨, 해제 후 재확정 시도는 장소 중복으로 막힘(의도한 동작)을 확인했습니다. 화면은 브라우저에서 확인이 필요합니다.

## 2026-11-24 (예약 장부)
- **한 일:** 제안을 "확정"으로 바꾸면 장소와 날짜를 예약 장부(`bookings`)에 기록합니다. 확정을 풀거나 제안을 삭제하면 지웁니다. 같은 사용자의 같은 장소와 날짜는 한 건만 들어가고, 기존 사내 예약(JSON)과 겹치면 확정을 막습니다. 장소 가용성 조회는 장부를 반영해서, 확정된 제안이 잡은 날짜는 "사용 불가"로 답합니다. 일정과 장비 화면의 장소 탭 맨 위에 예약 장부 목록을 넣었습니다.
- **제약:** 장비 재고는 아직 장부에 반영하지 않습니다. 장소와 날짜가 없는 제안은 확정할 수 없습니다.
- **확인:** 임시 DB에서 확정, 같은 날 중복(409), 사내 예약 겹침(409), 날짜 없음(400), 해제 후 재확정, 장소 조회 반영, 장부 목록을 확인했습니다. 화면 표시는 브라우저에서 확인이 필요합니다.

## 2026-11-24 (제안 삭제)
- **한 일:** `DELETE /api/proposals/{id}`와 `proposals_db.delete_for_user`를 추가했습니다. 제안과 이력을 함께 지우고, 마지막 분석 결과가 그 제안이면 비웁니다. 제안 상세 화면에 "제안 삭제" 버튼을 넣었고, 확인 창을 한 번 거칩니다. 되돌릴 수 없고, 보관(숨김) 기능은 아직 없습니다.
- **확인:** 임시 DB에서 본인 삭제, 다른 사용자 차단(404), 두 번째 삭제(404), 이력 제거, 토큰 없음(401)을 확인했습니다. 확인 창과 이동은 브라우저에서 확인이 필요합니다.

## 2026-11-24 (메인 화면 단순화)
- **한 일:** `/event` 메인을 `static/event.html`로 새로 만들었습니다. 제안 입력창을 가운데 두고, 아래에 최근 제안 10건과 검색을 둡니다. 왼쪽은 사용자, 화면 링크(일정과 장비, 검토 분석 보기), 로그아웃만 둡니다. 보내면 분석 페이지로 바로 이동합니다. 프롬프트 캐시 누적과 대화 목록은 메인에서 뺐습니다. 캐시 수치는 분석 페이지의 "단계별 토큰과 캐시"에 있습니다. IT 화면(`index.html`)은 그대로 두고 비공개 상태입니다.
- **확인:** `/event`, `/event/analysis`, `/event/schedule`는 200, `/it`는 404, 로그인 후 제안 목록 API가 2건을 돌려줍니다. 화면 배치와 보내기 흐름은 브라우저에서 확인이 필요합니다.

## 2026-11-24 (화면 이름 변경: 행사 콜 데스크)
- **한 일:** 행사 화면의 이름을 "행사 제안 검토"에서 "행사 콜 데스크"로 바꿨습니다. 메인, 분석, 일정과 장비 페이지의 상단바, 탭 제목, 화면 라벨에 반영했습니다. 상단 좌측 이름을 누르면 메인 페이지로 돌아갑니다.

## 2026-11-24 (일정과 장비 한 페이지로 통합, 장비별 보기)
- **한 일:** 달력, 장소, 장비 보기를 `/event/schedule` 한 페이지의 탭으로 합쳤습니다(`?view=calendar|venues|equipment`). `/event/calendar`, `/event/venues`는 새 주소로 이동합니다. 장비 보기는 등록된 장비마다 보유, 사용 가능 수량을 보여 주고, 날짜별 요청 합계가 사용 가능 수량을 넘으면 "재고 초과"로 표시합니다. 등록되지 않은 장비는 따로 모읍니다. 제안의 장비 목록은 등록된 이름과 수량으로 바꿔 `/api/calendar`에 함께 넣었습니다.
- **제약:** 사용 가능 수량은 현재 재고 기준입니다. 날짜별 재고 변화는 아직 반영하지 않습니다. 수량이 없는 요청(예: "빔프로젝터")은 1개로 셉니다.
- **확인:** 세 탭의 주소와 이전 주소 이동, 장비 파싱(무선 마이크 4개 두 건이 12월 5일에 겹쳐 재고 5개를 넘는 경우)을 API로 확인했습니다. 화면 배치는 브라우저에서 확인이 필요합니다.

## 2026-11-24 (행사 달력 보기)
- **한 일:** `/event/calendar` 페이지와 `GET /api/calendar`를 추가했습니다. 제안의 일정에서 "N월 N일"을 읽어 달력 칸에 올립니다. 같은 날짜, 같은 장소가 두 건 이상이면 "장소 겹침"으로 표시합니다. 날짜를 읽지 못한 제안은 아래 "날짜 미정" 목록에 모입니다. 제안 화면 상단에 "달력 보기" 링크를 넣었습니다.
- **제약:** "다음 주", "11월 셋째 주 토요일"처럼 날짜가 "N월 N일"이 아니면 날짜 미정으로 갑니다. 연도는 2026년으로 고정합니다.
- **확인:** API가 제안 2건(둘 다 2026-12-05, 대강당)을 올바르게 돌려주고, 토큰 없으면 401입니다. 달력 화면 배치는 브라우저에서 확인이 필요합니다.

## 2026-11-24 (콜시트 엑셀 내보내기)
- **한 일:** `it_web/callsheet.py`로 제안 한 건을 엑셀 콜시트로 만듭니다. 상태, 담당자, 분류, 장소, 일정, 인원, 예산, 장비(추출값), 조건 검사, 제안 원문, 이력을 담습니다. 값이 없으면 '없음'으로 적고, 지어내지 않습니다. `GET /api/proposals/{id}/callsheet`로 받고, 제안 상세 화면에 "콜시트 내려받기" 버튼을 넣었습니다.
- **확인:** 제안 2번으로 엑셀을 만들어 내용을 읽었습니다. 토큰 없음(401), 다른 사용자(404)를 확인했습니다. 버튼 클릭과 파일 저장은 브라우저에서 확인이 필요합니다.

## 2026-11-24 (에이전시 1단계: 제안 저장과 상태 관리 시작)
- **한 일:** `it_web/proposals_db.py`를 추가했습니다(SQLite, `data/proposals.db`, 로컬 전용). 행사 제안을 보낼 때마다 저장하고, 상태 변경, 담당자, 메모를 이력으로 남깁니다. API는 `/api/proposals`(목록, 검색, 상태 필터), `/api/proposals/{id}`, 그리고 상태, 담당자, 메모 변경 엔드포인트입니다. 제안 화면 왼쪽에 제안 목록을 두고, 항목을 누르면 `/event/analysis?id=N`에서 상태, 담당자, 메모, 이력을 봅니다.
- **확인:** 임시 DB로 저장, 상태 변경, 담당자, 메모, 다른 사용자 접근 차단(404), 토큰 없음(401), 잘못된 상태(400)를 확인했습니다. 실제 채팅과 화면 배치는 브라우저에서 확인이 필요합니다.
- **범위 메모:** SPEC의 에이전시 1단계 완료 기준을 추가했습니다. 견적, 콜시트, 파일 업로드, 알림은 아직 아닙니다.

## 2026-11-24 (행사 화면 정리, 분석 페이지 분리)
- **한 일:** 행사 화면 왼쪽의 보유 장소·장비 목록을 숨겼습니다. 오른쪽 분석 패널(처리 과정, 분류와 추출, 조건 검사, 도구 호출, 토큰, 채점)을 `/event/analysis` 페이지로 옮겼습니다. 마지막 턴의 결과는 `sess.last_analysis`에 저장하고 `/api/analysis`로 읽습니다.
- **확인:** `/event`, `/event/analysis`, `/it`(404), `/api/analysis`(토큰 없음 401)의 응답을 확인했습니다. 저장된 결과를 넣고 읽는 것도 확인했습니다. 실제 채팅 호출은 하지 않았습니다.

## 2026-11-24 (IT 화면 비공개, 행사 화면 사이드바 수정)
- **한 일:** `ENABLE_IT_PAGE = False`로 `/it`을 404로 막았습니다. `/`는 `/event`로 이동합니다. IT 코드와 `/api/chat`은 그대로 둡니다. 행사 화면 왼쪽 사이드바는 IT 자산 대신 그 사용자의 장소와 장비(`venues`, `equipment`)를 보여 줍니다.
- **원인:** 행사 화면 사이드바가 IT 자산 목록을 그대로 쓰고 있었습니다. 서버는 예전 코드로 떠 있어서 `/event`가 404였습니다(재시작으로 해결).
- **확인:** `/`, `/it`, `/event`의 응답과 로그인 응답의 장소·장비 목록을 확인했습니다. 실제 화면은 브라우저에서 확인하지 않았습니다.
- **다시 켜기:** `it_web/app.py`의 `ENABLE_IT_PAGE`를 `True`로 바꾸면 됩니다.

## 2026-11-24 (웹 화면 IT 문의와 행사 제안 분리)
- **한 일:** 한 화면의 IT/행사 전환 버튼을 없애고 주소로 나눴습니다. `/it`(IT 문의), `/event`(행사 제안), `/`는 `/it`으로 이동합니다. 같은 `index.html`에 서버가 `data-domain`만 넣고, 스크립트가 페이지마다 제목, 로그인 문구, 입력 안내, 보이는 카드를 바꿉니다. IT 페이지에는 행사 양식과 조건 검사 카드가, 행사 페이지에는 자산 재분석 상자가 나오지 않습니다.
- **확인:** 세 주소의 응답과 `data-domain` 값, 스크립트 문법을 확인했습니다. 실제 화면은 브라우저에서 확인하지 않았습니다.
- **주의:** 로그인 토큰은 주소와 상관없이 같은 탭에서 공유됩니다.

## 2026-11-24 (분류 혼합 문항 정리)
- **한 일:** 분류 hard·expert 틀린 4문항(clt-084, 097, 119, 176)을 평가셋에서 뺐습니다. 정답 규칙(요청 대상 기준, 판단 불가 시 제외)을 `llm_W1_work/eval/gen/CLS_LABEL_RULES.md`에 기록했습니다. 제가 읽고 판단한 것이며 사람 검토가 아닙니다.
- **결과:** `cls_tiered200.jsonl` 188문항 (normal 64, hard 64, expert 60). 이전 실행(192문항, 0.979)과 직접 비교하지 않습니다.
- **미완:** 혼합 패턴을 규칙으로 다시 생성하는 작업. API 호출과 재실행이 필요해서 승인 대기.

## 2026-11-24 (추출 채점 버그 수정, 재채점)
- **한 일:** `eval_extract.py`의 `value_ok`가 값을 첫 근거 표기에서 잘라서, 항목마다 근거가 붙은 여러 장비 값의 뒤 항목을 놓치던 버그를 고쳤습니다. `strip_evidence()`가 '(근거: ...)'와 '("원문")' 두 형식의 괄호를 모두 뺍니다. 저장된 응답 13개 실험을 API 호출 없이 다시 채점했습니다.
- **결과:** 난이도 세트 추출 필드 정확도 0.9025 → 0.9925 (장비 0.61 → 0.97). 초기 베이스라인 0.7975 → 0.9750, 추출 v2 0.8425 → 0.9725. 139문항 v2, v3는 0.002 정도 올랐습니다. v4가 최고인 결론은 그대로입니다.
- **정리:** `results/extract_results.csv`는 실험당 한 행으로 줄였습니다(재채점된 값). 수정 전 파일은 scratchpad에 백업이 있습니다. 빈 폴더 `runs_extract/20261124-122638_perf-ext-json`은 지웠습니다.

## 2026-11-24 (새 평가셋 3종 생성)
- **한 일:** `llm_W1_work/eval/gen/make_eval_sets.py`로 평가셋 3종을 만들었습니다. 추출 200문항(슬롯 기반, 정답 자동), 채점 200문항(상태 기반, 루브릭 v5 규칙을 코드로 적용), 분류 202문항(어려운 패턴 지정, Haiku 생성, 정답은 지정 유형).
- **주의:** 채점 정답은 같은 규칙을 만든 사람이 적용한 것이라 독립 검토가 아닙니다. 분류 정답은 모델 검증을 하지 않았습니다. 문장 말투는 템플릿이라 실제 제안서와 다릅니다. 평가 실행과 사람 검토는 아직 하지 않았습니다.
- **다음 할 일:** 분류 정답 샘플 검토, 기존 모델을 세 셋에 실행.

## 2026-11-24 (조건 항목 전부 반영)
- **한 일:** (1) 제안서 양식 입력 추가(행사 제안 화면, 같은 채팅 흐름). (2) 등록되지 않은 장비도 검사: 추출에 장비 이름 목록을 넣고 미등록 장비는 "재고 확인 불가"로 표시. (3) IT 요청 파이프라인 분류, 추출, 채점을 JSON Schema 출력으로 변경. (4) CoT: 분류는 주된 목적, 근거, 판정 순서로 쓰고, 행사 채점은 항목별 확인 결과를 먼저 쓴 뒤 점수를 냄. (5) 주요 파라미터: 단계별 max_tokens와 effort를 지정(분류, 채점 low, 추출 기본값). (6) 한 변수 실험: 베이스라인 0.9712 → +판정 규칙 0.9784 → +예시 0.9928 (분류 139문항, 실행마다 1~2문항 잡음 있음).
- **결정:** temperature는 이 모델의 API가 거부하므로 설정하지 않는다. 비용은 단가가 없어 토큰으로만 비교한다. 단가를 받으면 비용 열을 채운다. 행사 채점의 정답은 제가 만들었으므로 독립 검토는 되지 않았다.
- **단가:** 공식 가격 페이지 검색 결과로 claude-haiku-5-5 입력 0.10, 출력 0.50 USD/MTok(100K 이하)을 적용하고 perf 기록의 비용을 다시 계산. 공용 API 청구와 다를 수 있으므로 확인 필요.
- **다음 할 일:** 웹 화면에서 양식과 미등록 장비 표시를 브라우저로 확인. 청구 단가를 공용 API 관리자에게 확인.

## 2026-11-24 (공통 필수 조건: 구조화 출력, 파라미터, 성능 비교)
- **한 일:** (1) Structured Outputs(output_config.format, JSON Schema)로 분류, 추출, 채점 모듈을 만들고(`llm_*_json.py`), 웹 행사 파이프라인도 JSON Schema 출력으로 바꿈. (2) temperature는 claude-haiku-5-5 API가 거부함(400, Extra inputs not permitted)을 확인하고, 대신 output_config.effort(low, high)를 실험 변수로 씀. (3) 평가 스크립트에 응답 시간, 입출력 토큰, 호출 수 기록을 추가하고 `results/perf_results.csv`와 엑셀 "성능 비교" 시트로 내보냄.
- **결과:** 분류: 텍스트 기본 0.9784, JSON 0.9928, effort low 1.0000, effort high 0.9856. 추출: 텍스트 0.9820, JSON 0.9838, effort low 0.9766. 채점: 텍스트 0.9279, JSON 0.9688, effort low 0.9296. JSON은 응답 시간이 약 1.5~2배, 토큰이 약 1.3~2배 든다. effort low는 응답 시간을 줄이고 품질 차이는 작다.
- **결정:** 실험 한 번씩이라 1~2문항 차이는 실행마다 달라질 수 있는 잡음으로 본다. 단가가 없어 비용은 토큰 수로만 비교한다. IT 요청 파이프라인은 아직 텍스트 태그 방식이다.
- **다음 할 일:** 실행을 여러 번 반복해 차이의 폭을 확인. IT 파이프라인도 JSON Schema로 바꿀지 결정. 단가를 정하면 비용 열을 채움.

## 2026-11-24 (루브릭 v5 승인 및 적용)
- **한 일:** 사용자 승인으로 루브릭 v5 적용 (예정은 확정, 외부·허가·날씨는 신호 1개, 월·계절 일시는 완성도 인정, 정할 예정·조율 중은 위험 신호). 헬드아웃 sh-08, sh-10 완성도 정답을 이 규칙에 맞춰 1→2로 정정. 웹 서비스의 채점 프롬프트를 v5로 교체. 엑셀 재내보내기.
- **결과:** 60문항 계획 완성도 0.9667, 운영 위험 0.9500 (macro F1 0.9246, 0.9333). 독립 헬드아웃 30문항 계획 완성도 1.0000, 운영 위험 0.9333 (macro F1 1.0000, 0.8987). v3, v4보다 높다.
- **결정:** 헬드아웃 정정은 승인된 규칙을 적용한 것이며 v5 결과를 보고 고친 것이 아니다. 단 규칙 승인 전에 평가 결과를 본 상태에서 정정했으므로 과대평가 가능성이 있다. 남은 오차는 sh-13(위험 2 예측, 정답 1), sh-02(위험 1 예측, 정답 0), 60문항 일부 모델 계수 오류로 기록만 한다.
- **다음 할 일:** 서비스 화면 브라우저 확인, 제안서 입력 방식 결정, 조건 검사 장소 조회 항상 수행 여부 결정.

## 2026-11-24 (독립 헬드아웃 스코어링 30문항)
- **한 일:** 스코어링 독립 헬드아웃 30문항 작성 (`llm_W1_work/eval/scoring_heldout.jsonl`). 정답은 루브릭 v4 규칙을 먼저 적용해 적었고 모델 출력은 보지 않았다. v3와 v4 평가.
- **결과:** v4 계획 완성도 0.9667, 운영 위험 0.8333 (macro F1 0.9450, 0.7723). v3 계획 완성도 0.9667, 운영 위험 0.8667 (macro F1 0.9262, 0.8265). 운영 위험 기준 v3가 조금 높지만 6문항 차이라 우열은 불확실하다.
- **결정:** 헬드아웃 정답은 결과를 보고 고치지 않고 동결한다. 불일치 원인을 세 종류로 나눠 기록했다. (1) 루브릭 모호성: "예정"을 미정으로 셈(sh-02), 외부·허가·날씨를 종류별로 따로 셈(sh-11, sh-17). (2) 모델 과다 계수: 장비 업체 미정과 예산 미정을 과하게 셈(sh-13). (3) 정답 쪽 모호성: 월·계절만 있는 일시를 완성도에서 인정할지(sh-08, sh-10), 장비 누락 판단(sh-18).
- **다음 할 일:** 루브릭 v5 후보 — "예정"은 확정으로 본다, 외부·허가·날씨 신호는 한 종류라도 있으면 1개, 월·계절 일시는 완성도에서 인정하되 "정할 예정·조율 중"이면 위험 신호. 이 규칙을 사용자가 승인한 뒤 헬드아웃 정답 재검토.

## 2026-11-24 (스코어링 정답 검토, v4 재평가)
- **한 일:** 스코어링 정답 60개 검토. 원문에 항목이 없으면 미정으로 센다는 규칙을 적용해 sc-019(운영 위험 1→2: 장비 미언급 누락)와 sc-051(운영 위험 1→2: 장소가 '예약 가능 여부'라 미확정)을 고쳤다. 루브릭 v4(원문에 항목이 없으면 미정)를 만들어 평가.
- **결정:** v4 결과 계획 완성도 0.9667, 운영 위험 0.8667 (정정 전 정답 기준). 정정 후 정답으로 저장된 예측을 다시 채점하면 v3는 위험 0.7500, v4는 위험 0.9000 (macro F1 0.8099 → 0.9211). 정정은 규칙을 그대로 적용한 것이며 예측을 보고 정답을 맞춘 것이 아님을 명시한다. 다만 정답 작성자와 루브릭 작성자가 같아 독립 검증은 아니다.
- **다음 할 일:** 독립 채점자에게 정답 검토받기, 새 헬드아웃 20~30문항 구성.

## 2026-11-24 (과제 전체 구현)
- **한 일:** (1) 스코어링 평가: 계획 완성도와 운영 위험(각 0~2) 60문항, v1(기준 없음)과 v2, v3 실험. v3가 계획 완성도 0.9667, 운영 위험 0.7833. (2) 분류 헬드아웃 40문항: baseline과 v2 모두 39/40. (3) 행사 파이프라인에 분류(공연·체험·판매)와 추출(인원·예산·장비·일정)을 추가하고 채점을 계획 완성도·운영 위험으로 바꿈. (4) 조건 검사: 장소 수용 인원, 예약 날짜, 장비 재고, 필수 정보 누락을 조회 결과로 판정하고 화면에 위반·부족으로 표시. (5) 평가 결과를 엑셀 한 파일로 내보내는 스크립트.
- **결정:** 스코어링 기준은 과제 문구(계획 완성도, 운영 위험)를 따른다. 운영 위험은 확정되지 않은 값(미정, 협의)만 신호로 센다. 명시된 "없음"은 신호가 아니다. 조건 검사는 모델 판단 없이 조회 결과만 비교한다. 장소 예약은 날짜별이라 이번 턴 조회만 본다.
- **다음 할 일:** 스코어링 정답 검토와 헬드아웃 구성, 분류 clh-24 정답 검토, 무대 설치 장비 기준 확정, SPEC.md 작성.

## 2026-11-24 (추출 태스크 검증)
- **한 일:** 추출 평가셋 100 → 139문항 확장, 정성평가 아티팩트 작성. 채점기 규칙 수정(숫자·없음 판정, 인용문 처리)후 저장 응답 재채점. v3, v4 프롬프트 작성 후 139문항 실험. 헬드아웃 40문항(튜닝 미사용)으로 baseline, v2, v4 비교.
- **결정:** 결과는 v4 채택 후보. 헬드아웃 필드 정확도 baseline 0.9812, v2 0.9688, v4 0.9938. v4는 139문항(튜닝 세트)에서도 0.9820으로 최고. 채점 규칙은 저장 응답 재채점으로만 바꾸고 API는 다시 호출하지 않음. 정답 기준이 애매한 문항(무대 설치, 준비물, 기본 설치 장비)은 정답을 바꾸지 않고 기록만 함.
- **다음 할 일:** 분류 태스크도 헬드아웃 검증. 무대 설치 비용의 장비 기준 확정. SPEC.md 목표 작성.

## 2026-11-24
- **한 일:** 작업 상태 관리 체계 설정. CLAUDE.md에 규칙 추가, docs/SPEC.md · docs/STATE.md · docs/HISTORY.md 생성.
- **결정:** SPEC.md · STATE.md만 `@`로 가져와 매 세션 자동 로드. HISTORY.md는 가져오지 않음.
- **다음 할 일:** docs/SPEC.md의 목표와 완료 기준 작성.
