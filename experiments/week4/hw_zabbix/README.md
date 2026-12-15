# 4강 숙제 · Zabbix + MCP (배달앱 주문 운영 AX)

3강 설계서 "배달앱 주문 운영 AX"의 장애 보상 흐름을 실제로 돌리기 위한 코드다.
기록 형식은 설계서의 "가상 데이터·로그 형식" 표와 같다. LLM API를 쓰지 않는다.

| 파일 | 하는 일 |
|---|---|
| `order_api.py` | 가짜 주문 API. 주문 생성, 결제, 배달 진행, 장애 스위치(`/admin/fault`: none, error, slow). Zabbix용 `/health`, `/metrics` |
| `order_mcp.py` | order-mcp: `get_order`, `get_events`, `find_affected`(장애 시간대 피해 주문과 고객) |
| `zabbix_mcp.py` | zabbix-mcp: `get_incident`(발생·복구 시각, 심각도), `list_problems`. 환경변수 `ZABBIX_URL`, `ZABBIX_TOKEN` |
| `fake_zabbix.py` | 로컬 점검용 가짜 Zabbix API (`event.get`, `problem.get`) |
| `make_sample.py` | 샘플 기록 40건 (18:00~18:12:30 장애) |
| `check_mcp.py` | LLM 없이 MCP 도구를 직접 호출해 점검 (3강 방식) |
| `test_local.py` | 전체 흐름 테스트 (네트워크·LLM 없음) |

## 로컬 실행 (이 폴더에서, 프로젝트 venv)

```
../../../venv/bin/python test_local.py          # 모두 통과
../../../venv/bin/python make_sample.py
../../../venv/bin/python check_mcp.py --fake    # 가짜 Zabbix로 MCP 점검
../../../venv/bin/uvicorn order_api:app --port 8090
```

2026-12-15 로컬 결과: 테스트 통과. 샘플에서 `find_affected`가 피해 주문 12건(결제 실패·취소 8, 배달 지연 4), 고객 10명을 뽑았고, `get_incident`가 1001번 장애의 발생 18:00:00, 복구 18:12:30(750초)을 돌려줬다.

## 서버 (hermes, 2026-12-15 설치)

hermes가 강의 발급 서버다(Lighthouse 서울, 2 vCPU, 2GB). 파일은 `~/hw_zabbix/`, 비밀값은 `~/hw_zabbix/server/.env`(권한 600, 서버에서 만듦, 출력 금지). API 토큰은 컨테이너 안 `/data/zabbix_token`(600).

- 구성(`server/docker-compose.yml`, 프로젝트 `hwzbx`): PostgreSQL 16, Zabbix 7.0 서버·웹, 가짜 주문 API, 트래픽 생성기. 컨테이너별 메모리 상한(192/256/192/160/64MB). 웹 127.0.0.1:8081, API 127.0.0.1:8090 (외부 미공개).
- 설정: `docker exec hwzbx-order-api python setup_zabbix.py` (관리자 비밀번호 변경, 항목 4개, 트리거 3개, 토큰). Zabbix 캐시는 8MB에서 멈춰 32MB로 올렸다.
- 메모리: 가용 1158MB → 915MB. 기존 앱(80, 8080) 계속 200.
- 장애 시연: `docker exec hwzbx-order-api python fault.py error|slow 3|none|metrics`
- 점검: `docker exec hwzbx-order-api python check_mcp.py --eventid <번호> --start <발생> --end <복구>`
- 웹 화면: PC에서 `ssh -L 8081:127.0.0.1:8081 hermes` 후 http://localhost:8081 (Admin, 비밀번호는 서버 .env의 ZBX_ADMIN_PASSWORD)
- 되돌리기: `cd ~/hw_zabbix/server && docker compose down` (기록까지 지우려면 `down -v`)

### 시연 결과 (KST, 서버 시계는 UTC+8)

- 짧은 장애 10:08:12~10:08:42(30초): Zabbix 문제 없음. "짧은 끊김 보상 제외"대로다.
- 긴 장애 10:10:42~10:14:13(3분 31초): 문제 이벤트 25 "결제 실패율이 2분 넘게 50%를 넘음"(높음), 발생 10:13:10, 복구 10:14:50.
- 발생 시각이 실제보다 약 2분 30초 늦다(2분 지속 조건 + 1분 지표). 그래서 `find_affected`의 여유를 앞 3분, 뒤 1분으로 나눴다.

| 시간대 | 잡힌 주문 | 고객 |
|---|---|---|
| 실제 긴 장애 (정답) | 53 | 38 |
| Zabbix 시각 그대로 | 16 (37건 누락) | 16 |
| Zabbix ± 5분 | 61 (짧은 장애 8건 섞임) | 42 |
| Zabbix, 앞 3분·뒤 1분 (고정 보정) | 53 | 38 |
| 실패율 이력 역산 `zabbix.get_outage_window` (기본) | 53 | 38 |

고정 보정은 이 장애에 맞춘 값이라, 기본은 실패율 이력에서 "실패율 > 0" 연속 구간을 찾는 방식으로 바꿨다(10:10:40~10:15:10, 이력 27개). 이력이 없을 때만 고정 보정을 쓴다. 실제 서비스라면 0 대신 평상시 실패율을 기준으로 잡는다.

## 서버 안의 Agent (숙제 03)

hermes에 Claude Code(구독 로그인)를 설치하고 `agent/ask.sh`로 묻는다. 내장 도구는 `--tools ""`로 모두 끄고, `agent/mcp.json`의 MCP(order, zabbix)의 조회 도구 7개만 허용한다. 모델 haiku. Hermes Agent는 LLM 키가 없어 쓰지 않았다.

2026-12-15 시연 (질문 3개, 각 4.6초·5.9초·7.7초):
1. 열린 장애: 없음 (`list_problems`)
2. 장애 25: Zabbix 10:13:10~10:14:50, 실제 10:10:40~10:15:10 (`get_incident`, `get_outage_window`)
3. 보상 대상: 피해 주문 53건, 고객 38명 (`get_outage_window` → `find_affected`)

실행 중 가용 메모리 최소 833MB, 기존 앱(80, 8080) 200 유지.
숙제·발표가 끝나면 서버에서 `~/.local/bin/claude auth logout`.


## 장애 보상 화면 (`/console`, 배달 운영 콘솔)

클로드챗 캔버스 추천안 "결정 우선"을 따른다. 왼쪽 장애 목록(사유 아이콘, 시간, 인원·금액, 상태), 가운데 결정 카드(대상 고객, 피해 주문, 총액, 등급, 결재 라인, 승인), 접는 근거(실제 피해·Zabbix 경보·짧은 끊김 막대), 고객 표(이름, 가게·메뉴), 오른쪽 사유별 고객 알림 미리보기와 처리 기록.
MCP와 같은 함수(`zabbix_mcp`, `order_mcp`)를 써서 화면과 Agent가 같은 답을 본다. Agent 질문창은 넣지 않았다(사용자 결정).

- 보기: PC에서 `ssh -L 8090:127.0.0.1:8090 hermes` 후 http://localhost:8090/console
- 장애 사유 3가지 (`causes.py`): 결제 오류 3,000원, 가게 접수 오류 5,000원, 배차 지연 2,000원. 사유마다 Zabbix 항목·트리거가 따로 있고, 그 사유의 실패율 기록으로 실제 시간대를 찾고, 그 사유의 피해만 뽑는다. 장애 내기: `fault.py error|store|dispatch|none`
- 이름: 고객·가게·메뉴는 `directory.py`의 가상 값 (코드 대신 표시)
- 정책(가상 값): `policy.json` (사유별 쿠폰, T1은 30명·100,000원 이하, T2는 500,000원 이하, 발송 대기 300초, 사유별 알림 문구)
- 지급 규칙 (`console_api.py`):
  - 등급은 서버가 다시 계산한다. T1은 규칙대로, T2는 상담원 명단(`staff.json`)의 상담원이 PIN을 넣어야(5번 틀리면 5분 잠금), T3는 화면에서 지급 안 함.
  - 같은 주문은 어느 장애에서든 한 번만 보상한다. 같은 장애 안에서는 고객당 한 번.
  - 승인 뒤 5분은 '발송 대기'이고 그동안 "발송 멈추기"를 할 수 있다. 지나면 '발송됨'.
  - 보류는 메모를 남긴다. 기록: `rewards.jsonl`, `approvals.jsonl`, `cancels.jsonl`, `holds.jsonl`
  - 고정 보정 시간대가 같은 사유 이웃 장애의 실제 시간대와 겹치면 겹친 부분을 잘라낸다(`zabbix_mcp.outage_window_impl`, Agent도 같은 값).
  - 시연에서 뺄 장애는 기록 폴더의 `hidden_incidents.json`.
- 상담원 추가: `docker exec hwzbx-order-api python add_staff.py 이름 --pin-file /data/pin_이름` (PIN은 화면에 안 찍고 0600 파일에만 쓴다)
- 테스트: `test_console.py` (가짜 Zabbix + 샘플), `test_local.py`
- 서버의 장애 (2026-12-15, 모두 아직 지급 안 함, 발표 시연용):
  - 25 결제 오류: 10:10:40~10:15:10, 53건, 38명, 114,000원, T2
  - 89 가게 접수 오류: 10:55:20~10:59:50, 48건, 33명, 165,000원, T2
  - 91 배차 지연: 11:01:30~11:05:50, 50건, 35명, 70,000원, T2
  - 87은 숨김: 화면 배포로 컨테이너를 재시작해 첫 가게 접수 오류 시도(10:52:29~10:55:10)가 끊긴 것. 89 화면에는 회색 '짧은 끊김'으로 보인다.

## 서버 안 Agent 다시 확인 (2026-12-15 11:2x, 새 MCP 도구)

장애 사유 3가지와 겹친 시간대 자르기를 넣은 뒤 `agent/ask.sh`로 다시 물었다(haiku, MCP 도구만). 세 답 모두 화면 값과 같다.

| 질문 | 답 | 시간 |
|---|---|---|
| 89번 사유와 실제 피해 시간, 경보와의 차이 | 가게 접수 오류, 10:55:20~10:59:50, 경보보다 2분 30초 앞 | 8초 |
| 91번 피해 주문·고객 (그 사유만) | 배차 지연, 50건, 35명 | 10초 |
| 87번 보상 시간대와 겹침 | 고정 보정, 89번과 겹친 끝부분을 잘라냄, 39건·28명 | 14초 |

`check_deploy` 도구를 추가했고 `ask.sh` 허용 목록에 넣었다(아직 Agent로 물어보지는 않음).

## 배포 Agent ↔ Zabbix (`server/deploy.sh`, `deploy_guard.py`)

오늘 장애 시험 중에 화면을 배포하다 컨테이너가 재시작돼 시험이 끊기고 장애 87이 따로 생겼다. 그래서 배포는 Zabbix에 먼저 묻고, 뒤에도 묻는다.

1. 배포 전 확인: Zabbix 열린 장애, 최근 2분 사유별 실패율(20% 넘으면), 장애 시험 중(`fault_mode`)이면 멈춘다.
2. Zabbix 유지보수를 건다(데이터는 계속 모으고 경보 알림만 멈춤). 끝나면 지운다.
3. 배포한다. 이전 이미지는 `hwzbx-app:prev`로 남긴다.
4. 배포 뒤 감시(기본 180초): 새 장애, 사유별 최대 실패율, 주문 API 응답. 나빠지면 바로 "되돌리기 권고"와 되돌리는 명령을 낸다.

판단 함수는 MCP 도구 `zabbix.check_deploy`와 같은 `deploy_check_impl`이라, 사람·스크립트·Agent가 같은 답을 본다. 기록은 `deploys.jsonl`.

hermes 실행 결과 (2026-12-15):

| 상황 | 결과 |
|---|---|
| 조용할 때 배포 (11:30, 11:42) | 통과 → 감시 정상 → 유지보수 지움 |
| 가게 접수 장애 시험 중 배포 (11:31) | 배포 전 확인에서 멈춤 (fault_mode=store, 실패율 21%) |
| 감시 중 결제 오류 40초 (11:38) | 되돌리기 권고 (결제 실패율 최대 36%), 되돌리는 명령 안내 |
| 장애 시험 직후 다시 배포 (11:34, 11:39, 11:41) | 최근 2분 실패율이 남아 있어 멈춤. 2분 지나서 통과 |

테스트: `test_deploy.py` (가짜 Zabbix, 유지보수 만들기·지우기 포함)

## Zabbix 대시보드와 보상 화면 링크

`setup_zabbix.py`가 대시보드 "배달 장애 보상"을 만든다: 사유별 실패율 그래프(3줄), 최근 1분 결제 수, 이 호스트의 장애 기록. 사유별 경보 3개에는 트리거 URL `http://localhost:8090/console#{EVENT.ID}`("보상 화면에서 열기")를 붙였다. Zabbix 화면에서 장애 이름을 누르면 나오는 메뉴에 있다. 주소는 `CONSOLE_URL`로 바꾼다.

## 시연 순서 (발표용)

1. PC에서 터널: `ssh -L 8090:127.0.0.1:8090 -L 8081:127.0.0.1:8081 hermes`
2. Zabbix(http://localhost:8081, Admin) → Dashboards → "배달 장애 보상": 그래프의 세 봉우리(10:10 결제, 10:55 가게 접수, 11:01 배차)와 장애 기록
3. 장애 기록에서 89번 이름 → "보상 화면에서 열기" → 보상 화면
4. 결정 카드, 근거 막대(경보가 2분 30초 늦은 이유), 고객 표, 알림 미리보기 설명 → 상담원 김상담 + PIN으로 승인 → "발송 대기", "발송 멈추기"
5. 서버 Agent: `ssh hermes ~/hw_zabbix/agent/ask.sh "장애 89번 피해 고객은 몇 명이야?"` → 화면과 같은 33명
6. 배포 Agent: `ssh hermes ~/hw_zabbix/server/deploy.sh` (조용하면 통과). 원하면 다른 창에서 `fault.py store`를 켠 채 실행해 멈추는 모습.
   **장애를 내 보인 뒤에는 2분 기다리고 배포 점검을 한다.** 최근 2분 실패율이 남아 있으면 배포 전 확인에서 멈춘다(의도한 동작).
7. 리허설 뒤 되돌리기: `docker exec hwzbx-order-api python reset_demo.py --yes` (지급·승인·멈춤·보류 기록만 `demo_backup/`으로 옮긴다)

## 속도: 끝난 장애 결과 저장 (`console_api._facts`)

끝난 장애의 결과(실제 시간대, 실패율 기록, 짧은 끊김, 피해 주문과 주문 표시)는 바뀌지 않으므로 처음 한 번만 계산해 기록 폴더의 `plan_cache/<장애 번호>.json`에 저장하고, 그 뒤로는 Zabbix에도 묻지 않고 파일만 읽는다(만료 없음).

- 저장 시점: 복구 5분 뒤(실패율 기록이 다 들어온 뒤). 고정 보정 시간대는 이웃 장애와 겹친 부분을 자르므로 30분 뒤.
- 지급·승인·발송 멈춤·보류와 "다른 장애에서 보상한 주문"은 저장하지 않고 매번 읽는다(기록이 작다).
- 진행 중인 장애는 주문 기록을 읽지 않는다. 저장 전 계산은 장애 시간대 근처 기록만 푼다(결제·이벤트는 시작 1분 전부터, 주문은 2시간 전에 만든 것부터, `C.read(since=...)`).
- `reset_demo.py`는 결과 저장 파일을 건드리지 않는다. 계산을 다시 하려면 `plan_cache/<번호>.json`을 지운다.
- hermes 측정 (12:07, 주문 기록 약 8천 줄): 장애 목록 1.48초 → 0.08초, 장애 한 건 0.38초 → 0.005초. 25·89·91의 숫자는 저장 전과 같다.

## 알려진 한계

- 트리거 URL 확인은 아래 항목 참고. 부하 생성기는 켜 둔다(실시간 결제 수와 Zabbix 그래프가 살아 있어야 시연이 자연스럽다).
- 트리거 URL의 `{EVENT.ID}`가 장애 번호로 바뀌는지는 Zabbix 화면에서 직접 눌러 확인해야 한다(API로는 확인 못 함).
