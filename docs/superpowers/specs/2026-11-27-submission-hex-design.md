# 설계: 손님 제출 경로의 헥사고날 · 클린 구조 (1차)

날짜: 2026-11-27 · 상태: 승인됨(2026-11-27). 구현 완료: 계획 docs/superpowers/plans/2026-11-27-submission-hex.md, 원장 .superpowers/sdd/2026-11-27-submission-hex/progress.md

## 1. 의도와 이유
- `it_web/app.py`(2,253줄)에 HTTP, LLM 호출, 제출 규칙, 저장이 섞여 있다. 제출 규칙(계정당 5건, 주소당 시간당 20건, 승인 상태)을 HTTP 없이 검사할 수 없다.
- 이번 목표: 손님 제출 규칙을 바깥 기술(FastAPI, SQLite, JSON 파일, LLM)과 떼어 놓는다. 나중에 저장소나 LLM을 바꿔도 규칙은 그대로 둔다.

## 2. 범위
- **포함 (손님 제출 경로 3개):**
  - `POST /api/guest/proposal` (미가입 제안)
  - `POST /api/proposals/upload` (손님 파일 제안)
  - `POST /api/chat` 중 `domain=event` (손님 채팅 제안)
- **제외:** 나머지 라우트(IT 채팅, 운영 기능, 자원, 평가, 고객 관리), 운영자 로그인, DDD(도메인 모델 설계), LLM 프롬프트 변경.

## 3. 목표와 비목표
- **목표:** 세 경로의 응답 형식, 상태 코드, 저장 결과를 **바꾸지 않는다**. 제출 규칙을 순수 파이썬 함수로 검사할 수 있게 한다.
- **비목표:** 기능 추가, 응답 형식 개선, IP 카운터의 저장 방식 변경(STATE 3번은 별도 결정), 전 기능 이전.

## 4. 구조 (의존 방향: 바깥 → 안쪽만 허용)

```
it_web/
  domain/submission.py      순수 규칙. 외부 import 없음.
  application/submission.py 유스케이스 3개. 포트(인터페이스)만 호출.
  ports.py                  Protocol 정의: 제안 저장, 사용자 저장, 분석기, 요청 카운터, 시각
  adapters/
    sqlite_proposals.py     proposals_db 감싸기
    json_users.py           USERS 딕셔너리와 save_users 감싸기
    event_analyzer.py       run_event_request 감싸기 (LLM 호출은 여기서만)
    memory_hit_log.py       _GUEST_IP_HITS 감싸기 (메모리 유지)
  routers/submission.py     FastAPI 라우트 3개 (얇은 어댑터)
  container.py              어댑터를 조립하는 곳 (유일한 조립 지점)
```

- **domain**: 판정 함수만 둔다. 예) `can_submit(status) -> bool`, `guest_limit_reached(count) -> bool`, `ip_limit_reached(hits, now) -> bool`. 입력은 값으로 받는다. `Session`, `USERS`, `HTTPException`을 쓰지 않는다.
- **application**: `submit_guest(login_id, password, message, ip)`, `submit_file(actor, filename, data)`, `submit_event_chat(actor, message)`. 각 함수가 domain 판정을 부르고, 포트로 저장과 분석을 한다. 오류는 도메인 예외(예: `LimitReached`, `NotApproved`)로 올리고, 라우터가 HTTP 코드로 바꾼다.
- **ports**: `typing.Protocol`로 정의한다. 예) `ProposalStore.create(owner, message, result)`, `ProposalStore.count_for_customer(cid)`, `UserStore.get(uid)`, `UserStore.create_guest(...)`, `Analyzer.analyze(message, request_id)`, `HitLog.hit(ip, now) -> int`.

## 5. 내가 정한 것 (승인 시 바꿀 수 있음)
1. **조립 위치**: FastAPI 의존성 주입이 아니라 `container.py`에서 한 번에 조립한다. 프레임워크에 묶이지 않기 위해서다.
2. **응답 형식**: 유스케이스는 기존 응답 dict를 그대로 돌려준다. 응답 형식을 바꾸지 않기 위해서다.
3. **세션 전달**: 유스케이스에는 `Session` 객체 대신 `user_id`, `customer_id`, `role`, `status` 같은 값만 넘긴다.
4. **IP 카운터**: 메모리에 두고, 저장 방식 변경은 하지 않는다.
5. **LLM 실패 처리**: `run_event_request`가 던지는 예외는 현재와 같이 라우터까지 올라가 같은 응답이 나와야 한다. 바뀌면 안 된다.

## 6. 테스트
- **기존 테스트 유지:** `test_guest`, `test_remaining`(업로드, IP 제한), `test_customer_security`, `test_customer_data` 등 HTTP 수준 테스트는 기대값을 바꾸지 않고 전부 통과해야 한다.
- **테스트 수정 한 곳:** 지금 테스트는 `A.run_event_request`, `A.save_users`, `A.USERS`, `A._GUEST_IP_HITS`를 직접 바꾼다. 이 대상을 어댑터 경계로 옮기는 것만 허용한다. 기대값은 바꾸지 않는다.
- **새 단위 테스트:** domain 판정(계정 상한 경계 5, 주소 상한 경계 20, 시각 창 1시간, 승인 상태별 가능 여부).
- **구조 검사:** `domain/`과 `application/`이 `fastapi`, `sqlite3`, `anthropic`, `app`을 import하지 않는지 확인하는 테스트 1개.

## 7. 완료 기준
- 테스트 8개 파일이 모두 종료 코드 0으로 끝난다(`it_web/tests/test_*.py` 직접 실행).
- 새 단위 테스트와 구조 검사 테스트가 통과한다.
- 세 라우트의 본문에 제한 규칙이 없고, 유스케이스를 호출만 한다.
- `app.py`의 해당 부분이 줄어든다. 줄 수는 완료 기준이 아니고 결과로 보고한다.

## 8. 위험
- 전역 상태(`USERS`, `SESSIONS`)를 어댑터로 감쌀 때 저장 시점이 바뀌면 사용자 파일이 다르게 기록될 수 있다. 테스트 임시 경로로 확인한다.
- 실제 사용자 파일(`data/users_db.json`, `data/proposals.db`)은 테스트가 건드리지 않아야 한다. 현재 테스트가 그렇게 짜여 있으므로 유지한다.
- LLM을 실제로 부르는 경로는 테스트에서 가짜로 바꿔 쓴다. 실제 호출 검증은 하지 않는다(API 비용).

## 9. 단계 (개략, 구현 계획에서 상세화)
1. domain 규칙과 단위 테스트
2. ports와 adapters
3. application 유스케이스
4. routers와 container, app.py의 세 라우트 교체
5. 전체 테스트, 구조 검사, app.py 줄 수 보고

## 10. 승인 요청
위 내용(특히 5번 내가 정한 것)으로 진행해도 되는지 알려 주세요. 승인되면 구현 계획을 세우고 진행합니다.
