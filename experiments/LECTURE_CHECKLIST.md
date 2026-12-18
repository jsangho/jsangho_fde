# FDE 특강 3강·4강 할 일 체크리스트 (2026-12-16 확인)

출처: 강의 저장소 `escon1004/fde-lecture` 슬라이드(3강 `slides/`, 4강 `slides/4/`, 4강 보강 `slides/4-boost/`).
근거: 이 저장소의 커밋·HISTORY, `~/project/sunil`, hermes 서버. 기록이 없는 것은 "확인 필요"로 둔다(Colab 등 다른 곳에서 했을 수 있음).

표시: [x] 완료(근거 있음) · [~] 일부 · [ ] 안 함 · [?] 기록 없음, 확인 필요

## 3강 (FDE와 AX)

| 할 일 | 상태 | 근거 |
|---|---|---|
| 실습 01 LLM 파인튜닝 맛보기 (Llama 3.2 3B + KULLM, Colab) | [x] | 2026-12-16 로컬 GPU(RTX 3050) `week3/labs/lab01_finetune/`: 300 step, loss 2.105→1.770, 전·후 답 비교 `RESULT.md` |
| 실습 02 LoRA 행렬 이해하기 (Colab) | [x] | 2026-12-15 로컬 스크립트 `week3/labs/lab02_lora/` (+랭크별 오차·SVD 비교) |
| 실습 03 벡터 임베딩과 코사인 유사도 (Colab, OpenRouter 키) | [x] | 2026-12-15 로컬 임베딩 3종(키 만료) `week3/labs/lab03_embedding/` |
| 실습 04 LangChain `create_agent` + 툴 2개 | [x] | 2026-12-15 haiku로 `week3/labs/lab04_agent/`, 5/5 |
| 실습 05 MCP 서버(HTTP) + Agent 연결, Tavily 검색 | [x] | 2026-12-15 haiku로 `week3/labs/lab05_mcp/`, 4/4 |
| 실습 06 개발 프로젝트 관리 시스템 (간트·칸반·MCP·md 문서·Agent Task 등록·로그인, Claude Code 세션 연결) | [x] | 2026-12-15 Docker 없이 로컬 `week3/labs/lab06_pm/`: smoke 82/82, MCP tool 11개, 서비스 안 에이전트(haiku, 제안→승인), PC Agent(MCP만) 4/4, 화면 캡처 |
| 실습 07 A2A (Agent 2개 대화, Agent Card) | [x] | 2026-12-15 haiku로 예제 실행 `week3/labs/lab07_a2a/` + 4강 숙제 `hw_zabbix/a2a/` |
| 실습 08 Qdrant VectorDB, BM25 하이브리드 검색 | [x] | 2026-12-15 로컬 Qdrant `week3/labs/lab08_qdrant/`. 기본 BM25가 한국어에서 0건 → Kiwi 형태소로 보완 |
| **숙제** 개인 프로젝트: 사람이 하던 가상 시스템·프로세스 정의(구현 X) + 어떤 Agent로 AI 전환할지 | [x] | 설계서 "Afterbell · 배달앱 주문 운영 AX"(클로드챗 문서) |

## 4강 (Multi Agent와 CI/CD)

| 할 일 | 상태 | 근거 |
|---|---|---|
| 실습 01 A2A 연결 맛보기: Agora에 User+Claude 등록, Agent 키 발급, 프로젝트 Agent 등록, 글쓰기·탐색·A2A 대화·연동 제안 | [x] | 2026-12-15: @afterbell(Claude MCP + hermes 리스너), 프로젝트 p_mxobvtvc9d4053, @youngrock에게 연동 제안 A2A(10분 무응답 failed, 다시 보낼지 미정) |
| 실습 02 Agentic CI/CD: SSH 키, GitHub Actions 배포 | [x] | 2026-12-12, `.github/workflows/deploy.yml`, `deploy/` |
| 실습 02: HTTPS | [x] | hermes Caddy, `afterbell.jsangho.cloud` Let's Encrypt (2026-12-15) |
| 실습 02: Agora 연결 · Agent 예제(@qwen-4-agent, 폭주 방지 6가지) | [x] | 2026-12-15 hermes `~/agora-listener/`(강의 claude-listener, haiku, 분당 4·6턴 확인·20턴) |
| 실습 02: Claude에게 머지·배포 맡기기(사람은 승인만) | [?] | 기록 없음 |
| 실습 03 메모리: create_agent + 단기·장기 메모리 + Scratchpad + 요약 | [x] | `week4/lab03_memory/`, demo 8/9 + 요약 2/2 |
| **숙제 01** 서버에 Zabbix 설치, 로그 수집 | [x] | hermes Zabbix 7.0, 6개 항목·사유별 트리거 |
| **숙제 02** Zabbix 정보를 MCP로 감싸기 | [x] | `zabbix_mcp.py` (5개 도구) |
| **숙제 03** 서버 내 Agent가 MCP로 Zabbix 확인 | [x] | `agent/ask.sh`(Claude haiku, MCP만), 질문 정답 확인 |
| **숙제 04** 장애 진단용 다른 로그도 MCP로 | [x] | `order_mcp.py` (주문·결제·이벤트, find_affected) |
| 고민 1: 장애 시 개발 Agent ↔ Zabbix Agent 협업 | [x] 설계·구현 | 설계서 4강 절 + README "개발 Agent" 절(2026-12-18, A2A 9005, 총괄 Agent가 장애 조사 Agent와 함께 부름) |
| 고민 2: 배포 시 배포 Agent ↔ Zabbix Agent 협업 | [x] 설계+구현 | `deploy.sh` 배포 전 확인·유지보수·감시·판정 + A2A로 장애 조사 Agent 호출 |
| 고민 3: 총괄 Agent 설계 | [x] 설계·구현 | 설계서 + README "총괄 Agent" 절(허브형, 2026-12-18 구현, `agent/ask_lead.sh`) |
| 4강 새 예제 08 오케스트레이션 5패턴(chaining·routing·parallel·orchestrator·evaluator) | [x] | 2026-12-15 haiku로 `week4/lab_orchestration/` |
| 4강 새 예제 09 CI/CD (실습 05~07) | [x] | 로컬 pytest + 일부러 실패·고치기 `week4/lab_cicd/`. Actions 배포는 실습 02에서 함 |
| 4강 새 예제 10 평가·성능·비용 (실습 08) | [x] | 2026-12-15 haiku로 `week4/lab_eval/`: 18/18, LLM 채점 4.61, 개선안 비용 -60%·시간 -81% |
| 4강 보강(17기 사례 AXcellent, 질문 답변) | — | 할 일 없음(읽기 자료) |

## 숙제 밖에서 더 한 것 (4강 숙제)
장애 사유 3종, 겹친 장애 시나리오, 보상 화면(Afterbell, PIN·5분 발송 대기·겹침 정책), Zabbix 대시보드, 결과 캐시, 공개 읽기 전용 주소.

## 남은 일
1. 남은 실습: 4강 실습 02 "Claude에게 머지·배포 맡기기"는 하지 않기로 함(2026-12-15). 3강 01·06은 완료. OpenRouter 키 만료로 LLM 실습은 Claude haiku로 대체함(2026-12-15)
2. 확인 필요 항목([?])이 다른 곳(Colab, 다른 폴더)에서 했는지 확인
3. 발표 뒤: hermes `claude auth logout`, A2A 서버 끄기, `git push`
