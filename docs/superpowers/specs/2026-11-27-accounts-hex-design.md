# 설계: 손님 계정과 생애주기의 헥사고날 이전 (2차)

날짜: 2026-11-27 · 상태: 범위 승인됨(1번 묶음), 이 문서 승인 대기

## 1. 의도와 이유
- 앞서 옮긴 제출 경로와 같은 방식으로, 손님 계정 기능을 규칙과 연결로 나눈다.
- 얻는 것: 상태 전이와 탈퇴, 미가입 정리 규칙을 HTTP 없이 검사하고, 저장소와 세션 정리를 바꿔도 규칙을 그대로 둔다.

## 2. 범위
- **포함 (라우트 13개):**
  - 손님 본인: `POST /api/my/password`, `GET /api/my/proposals`, `GET /api/my/proposals/{id}`, `POST /api/my/proposals/{id}/cancel`, `POST /api/my/notices/read`, `POST /api/my/profile`, `POST /api/my/withdraw`
  - 가입과 운영 처리: `POST /api/customer/signup`, `GET /api/customers/pending`, `GET /api/customer-accounts`, `POST /api/customers/{login_id}/decision`, `POST /api/customers/{login_id}/reset-password`
  - 운영 정리: `POST /api/guests/purge`
- **제외:** 로그인, 로그아웃, `/api/me`(세션 기반 공통 기능, 다음 묶음에서 다룸), 제출 경로(이미 완료), 운영 제안 관리, 자원, 문서, IT 채팅, DDD.
- **제외 이유:** 로그인과 세션은 모든 요청이 쓰는 기반이라 따로 옮겨야 안전하다.

## 3. 목표와 비목표
- **목표:** 응답 형식, 상태 코드, 한국어 메시지, 저장 결과를 바꾸지 않는다. 상태 전이 규칙과 탈퇴·정리 규칙을 순수 함수로 검사할 수 있게 한다.
- **비목표:** 기능 추가, 메시지 개선, 로그인 방식 변경, 세션 구조 변경.

## 4. 구조

```
it_web/
  domain/accounts.py        순수 규칙: 승인 상태 전이, 반려 사유 필수, 알림 보관 수, 미가입 정리 기준, 비밀번호 길이
  application/accounts.py   유스케이스 13개. 포트만 호출한다.
  ports.py                  AccountStore(사용자 레코드 읽기·쓰기, 알림, 비밀번호 해시), ProposalLinks(손님 제안 조회·취소·주최사 연결 끊기·마지막 활동), SessionRevoker(사용자 세션 끊기)
  adapters/stores.py        기존 JsonUserStore 확장 + SqlProposalLinks(PDB 감싸기) + SessionRevoker(SESSIONS 감싸기, 저장 포함)
  routers/accounts.py       라우트 13개 (얇은 어댑터)
  container.py              조립 추가
```

- **domain:** `transition(current, decision) -> new_status | error` (approve, reject, suspend, resume의 전이표), `needs_reason(decision)`, `notice_text(decision, reason)`, `is_idle_guest(last_activity, created_at, now, days)`, `password_too_short(pw)`.
- **application:** 손님 본인 유스케이스는 `Actor`(user_id, customer_id, kind)를 받는다. 운영 유스케이스는 권한이 맞는지 라우터가 확인하고, 응답 형식만 맞춘다.
- **세션 정리:** 비밀번호 변경, 재설정, 탈퇴, 정리는 해당 사용자의 세션을 끊는다. 이 부분은 `SessionRevoker` 포트로 옮긴다.

## 5. 내가 정한 것 (승인 시 바꿀 수 있음)
1. **인증 확인은 라우터에 둔다**: 기존 `auth(token, role)`을 그대로 쓴다. 유스케이스는 권한을 다시 검사하지 않는다. 이유: 역할 검사는 HTTP 관심사이고, 기존 테스트가 403과 401을 검사한다.
2. **알림 보관 수(50건)와 정리 기준(180일)은 도메인 상수로 옮긴다**. 값은 바꾸지 않는다.
3. **저장 방식 변경 없음**: 사용자는 여전히 `users_db.json`, 제안은 SQLite. 저장 시점(`save_users`)도 같은 자리에서 호출한다.
4. **테스트 대상 전역 참조**: 기존 테스트는 `A.save_users`, `A.SESSIONS`, `A._save_sessions`, `A.USERS`를 직접 쓴다. 이 값들은 어댑터가 호출 시점에 찾도록 람다로 넘기고, 기대값은 바꾸지 않는다.
5. **`/api/me`와 로그인은 다음 묶음**: 이번에는 손대지 않는다.

## 6. 테스트
- **기존 테스트 유지:** `test_customer`, `test_customer_data`, `test_customer_security`, `test_lifecycle`, `test_remaining`, `test_roles`, `test_core`가 모두 통과해야 한다.
- **새 단위 테스트:** 승인 상태 전이표(허용과 거절), 반려 사유 필수, 알림 문구, 미가입 정리 기준 경계(180일 정확히, 하루 전, 하루 후), 비밀번호 길이 경계.
- **동등성 비교:** 제출 경로에서 쓴 방식으로, 옛 코드(`data/backup/pre_hex_2/`에 복사본)와 새 코드에 같은 시나리오를 돌려 응답을 비교한다. 시나리오에는 승인, 반려, 정지, 재개, 탈퇴, 정리, 비밀번호 변경과 재설정, 알림 읽음을 넣는다.

## 7. 완료 기준
- 테스트 파일 전부 종료 코드 0.
- 새 단위 테스트 통과.
- 동등성 비교에서 차이가 타임스탬프와 토큰뿐이다.
- 13개 라우트의 본문에 규칙이 없고 유스케이스를 호출만 한다.

## 8. 위험
- 탈퇴와 정리는 여러 저장소를 바꾼다. 중간에 실패하면 일부만 지워질 수 있다. 기존 동작과 같은 순서를 유지하고, 순서를 바꾸지 않는다.
- 실제 사용자 파일은 테스트가 건드리지 않는다. 테스트는 임시 복사본과 저장 막기를 쓴다.
- 미가입 정리는 실제 데이터를 지우는 작업이다. 동등성 비교는 가짜 시각과 임시 데이터로만 돌린다.

## 9. 단계 (개략, 계획에서 상세화)
1. domain 규칙과 단위 테스트
2. 포트와 어댑터 확장
3. application 유스케이스
4. routers와 container, app.py의 13개 라우트 교체
5. 전체 테스트, 동등성 비교, app.py 줄 수 보고

## 10. 승인 요청
위 범위와 5번의 선택으로 진행해도 되는지 알려 주세요. 승인되면 구현 계획을 쓰고 진행합니다.
