# 설계: 운영 제안 관리의 헥사고날 이전 (3차)

날짜: 2026-11-27 · 상태: 사용자 지시("추천하는대로 계속")에 따라 승인으로 기록. 구현 기록: .superpowers/sdd/2026-11-27-proposals-hex/progress.md (계획 문서는 따로 쓰지 않음)

## 1. 의도와 이유
- 운영팀이 제안을 보고 바꾸는 핵심 기능을 규칙과 연결로 나눈다.
- 가장 복잡한 규칙은 "확정"이다. 장소와 날짜가 있어야 하고, 등록된 장소여야 하며, 내부 예약에 막히지 않아야 하고, 장비 남은 수량이 충분해야 한다. 이 규칙을 HTTP와 저장소 없이 검사할 수 있게 한다.

## 2. 범위 (라우트 9개)
- 목록과 상세: `GET /api/proposals`, `GET /api/proposals/{id}`
- 콜시트 내려받기: `GET /api/proposals/{id}/callsheet`
- 삭제: `DELETE /api/proposals/{id}` (마지막 분석 결과도 함께 비움)
- 손님 연결: `POST /api/proposals/{id}/customer`
- 상태 변경: `POST /api/proposals/{id}/status` (확정 시 장소·날짜·장비 장부 기록)
- 담당자: `POST /api/proposals/{id}/assignee`
- 메모: `POST /api/proposals/{id}/notes`
- 할인율: `POST /api/proposals/{id}/discount`

## 3. 제외 (다음 묶음)
- 견적과 계약서, 청구서, 회신 문안(`quote`, `contract`, `invoice`, `reply`), 할 일(`checklist`), 달력과 대기열(`calendar`, `queue`), 자원 관리(`resources`, `venues`), 대시보드, 설정, 데모 초기화, IT 채팅, 분석 화면, 평가 화면, 로그인과 세션.

## 4. 구조
```
it_web/
  domain/proposals.py       순수 규칙: 상태 목록, 날짜 읽기, 장비 요청 읽기, 이름 찾기, 확정 계획(장소·날짜·장비), 출처 이름
  application/proposals.py  ProposalService 9개 유스케이스. 포트만 호출.
  ports.py                  ProposalBook, BookingLedger, ResourceCatalog, OwnerDirectory
  adapters/proposals.py     PDB 감싸기, EVENTS 읽기, USERS 읽기
  routers/proposals.py      라우트 9개
  container.py              조립 추가
```
- 세션 처리(삭제 때 `last_analysis` 비우기)는 라우터가 한다. 서비스는 세션을 모른다.
- 콜시트 바이트 생성은 주입한 함수로 한다(`callsheet.build`). 서비스가 xlsx를 직접 알지 않는다.

## 5. 내가 정한 것
1. **확정 규칙의 검사 순서와 메시지는 현재 코드 그대로**: 장소·날짜 없음(400), 미등록 장소(400), 내부 예약 막힘(409), 장비 부족(409, 장비별 메시지), 장부 충돌(409). 순서를 바꾸지 않는다.
2. **상태 변경의 부수 효과 순서 유지**: 확정이 아니면 먼저 예약과 장비 장부를 푼 뒤 상태를 바꾼다.
3. **장비 남은 수량은 제안 자신을 뺀 값**으로 계산한다(기존과 같음).
4. **출처 이름 규칙 유지**: 주인 없음은 "운영팀 입력", 미가입은 "미가입 손님", 가입은 "손님 · 주최사명".
5. **도메인 상수 한 곳**: 상태 목록은 `domain/proposals.py`에 두고, 기존 `PDB.STATUSES`와 같은 값인지 테스트로 확인한다.

## 6. 테스트와 검증
- 단위: 확정 계획의 각 거절 경로와 메시지, 날짜 읽기, 장비 요청 읽기, 이름 찾기, 출처 이름.
- 기존 테스트 유지: 제안 관련 테스트(`test_core`, `test_customer*`, `test_guest` 등)가 모두 통과해야 한다.
- 동등성: 확정, 취소(미확정 전환), 장소 없음, 장소 막힘, 장비 부족, 삭제, 담당자, 메모, 할인, 목록 필터, 콜시트 응답 헤더를 옛 코드와 새 코드에 돌려 비교한다.
- 라우트 표(OpenAPI 경로와 메서드)가 이전과 같아야 한다.

## 7. 위험
- 확정은 여러 장부(예약, 장비, 상태)를 바꾼다. 중간 실패 시 일부만 남을 수 있다. 기존 순서를 그대로 둔다.
- 실제 데이터 파일은 테스트가 건드리지 않는다. 임시 DB와 저장 막기를 쓴다.
