"""행사 제안 웹 서비스 백엔드 (FastAPI + Anthropic Messages API, SDK 외 프레임워크 없이 구성).

구조
- 행사 제안 요청 1건 = 대화 응답(장비·장소 도구 호출 루프) → 채점. 손님과 운영자 모두 같은 흐름을 쓴다.
- 상태(STATE): 로그인한 사용자 ID로 세션을 만들고, 도구는 그 사용자의 데이터만 조회한다.
- 숏텀 메모리: 최근 WINDOW_TURNS 턴의 행사 대화 원문을 세션에 보관한다.
- 프롬프트 캐싱: 고정 지시문(tools + system)을 맨 앞에 두고 cache_control을 달아 재사용한다.
  요청마다 바뀌는 값은 마지막 user 메시지에만 넣는다.
- IT 문의 기능은 2026-11-27에 삭제되었다.
"""

import datetime
import json
import os
import re
import time
import uuid
from pathlib import Path

import anthropic
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from apps.event_desk.adapters.outbound.repositories import proposals_db as PDB
from apps.event_desk.adapters.outbound.repositories import proposal_files as PF
from apps.event_desk.adapters.outbound.repositories import callsheet as CS
from apps.event_desk.adapters.outbound.repositories.proposals import EventsResourceBook, PdbBookingLedger
from apps.event_desk.adapters.outbound.repositories.stores import MemoryHitLog
from apps.event_desk.app.use_cases.interactor.submission import Actor, SubmissionError, customer_view as submission_customer_view
from apps.event_desk.dependencies.providers import build_event_analysis, build_account_service, build_document_service, build_proposal_service, build_resource_service, build_schedule_service, build_auth_service, build_customer_service, build_dashboard_service, build_evaluation_service, build_settings_service, build_submission_service, build_task_service
from apps.event_desk.adapters.inbound.api.v1.documents import build_documents_router
from apps.event_desk.adapters.inbound.api.v1.submission import build_router
from apps.event_desk.adapters.inbound.api.v1.accounts import build_accounts_router
from apps.event_desk.adapters.inbound.api.v1.proposals import build_proposals_router
from apps.event_desk.app.use_cases.interactor.proposals import ProposalError
from apps.event_desk.app.use_cases.interactor.documents import DocumentError
from apps.event_desk.app.use_cases.interactor.resources import ResourceError
from apps.event_desk.app.use_cases.interactor.tasks import TaskError
from apps.event_desk.app.use_cases.interactor.settings import SettingsError
from apps.event_desk.adapters.inbound.api.v1.tasks import build_tasks_router
from apps.event_desk.adapters.inbound.api.v1.schedule import build_schedule_router
from apps.event_desk.adapters.inbound.api.v1.settings import build_settings_router
from apps.event_desk.adapters.inbound.api.v1.customers import build_customers_router
from apps.event_desk.adapters.inbound.api.v1.dashboard import build_dashboard_router
from apps.event_desk.adapters.inbound.api.v1.session_state import build_session_state_router
from apps.event_desk.adapters.inbound.api.v1.evaluation import build_evaluation_router
from core.adapters.inbound.api.v1.pages import build_pages_router
from apps.event_desk.adapters.inbound.api.v1.auth import build_auth_router
from apps.event_desk.app.use_cases.interactor.auth import AuthError
from apps.event_desk.app.use_cases.interactor.session_view import build_view as build_session_view
from apps.event_desk.app.use_cases.interactor.evaluation_page import EvaluationPageError
from apps.event_desk.app.use_cases.interactor import session_state as SS
from apps.event_desk.app.use_cases.interactor.customers import CustomerError
from apps.event_desk.adapters.inbound.api.v1.resources import build_resources_router
from apps.event_desk.domain.entities import settings as DS_SETTINGS
from apps.event_desk.domain.entities import auth as DA_AUTH
from apps.event_desk.domain.entities.chat_state import ChatSession
from apps.event_desk.domain.entities import event_rules as DE
from apps.event_desk.app.use_cases.interactor.accounts import AccountError
from apps.event_desk.domain.entities import accounts as DA
from apps.event_desk.adapters.outbound.repositories import customer_auth as CA
from apps.event_desk.adapters.outbound.repositories.llm.event_config import EVENT_TOOLS, EVENT_CLASSIFY_SCHEMA, EVENT_EXTRACT_SCHEMA, EVENT_PLAN_SCHEMA
from apps.event_desk.adapters.outbound.repositories.llm.event_prompts import EVENT_CHAT_SYSTEM, EVENT_CLASSIFY_SYSTEM, EVENT_EXTRACT_SYSTEM, EVENT_PLAN_SYSTEM
from apps.event_desk.adapters.inbound.api.schemas.app import ChatIn

BASE = Path(__file__).resolve().parents[1]
FRONTEND = BASE.parent / "frontend"  # 화면 소스(Next.js). 빌드 결과는 FRONTEND_OUT에 나온다.
FRONTEND_OUT = FRONTEND / "out"  # `npm run build`가 만드는 정적 화면
load_dotenv(BASE.parent / ".env")

MODEL = "claude-haiku-5-5"
api_key = os.getenv("CLAUDE_API_KEY")
if not api_key:
    raise RuntimeError("CLAUDE_API_KEY가 .env 파일에 설정되어 있지 않습니다.")
client = anthropic.Anthropic(api_key=api_key)

USERS = json.loads((BASE / "data" / "users_db.json").read_text(encoding="utf-8"))
EVENTS_FILE = BASE / "data" / "events_db.json"
EVENTS = json.loads(EVENTS_FILE.read_text(encoding="utf-8"))

Session = ChatSession  # 대화 상태 record는 domain/chat_state.py에 있다


SESSIONS: dict[str, Session] = {}


def save_users() -> None:
    """손님 계정 변경을 파일에 쓴다. 임시 파일에 쓴 뒤 바꿔 끼워서 중간에 깨진 파일이 남지 않게 한다."""
    tmp = (BASE / "data" / "users_db.json").with_suffix(".json.tmp")
    tmp.write_text(json.dumps(USERS, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, BASE / "data" / "users_db.json")




app = FastAPI(title="행사 제안 웹 서비스")


@app.middleware("http")
async def no_cache_pages(request, call_next):
    """화면 페이지와 정적 파일은 매번 서버에서 확인해 최신 버전을 보여 준다 (이전 캐시가 먼저 뜨는 것을 막는다)."""
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


# ---------- 공통 호출 유틸 ----------

SESSIONS_FILE = BASE / "data" / "sessions.json"


# 역할: 손님(customer), 운영자(staff), 개발자(dev). 계정에 role이 없으면 운영자로 본다(기존 계정 호환).
ROLES = DA_AUTH.ROLES


def user_role(user_id: str) -> str:
    return DA_AUTH.role_of_record(USERS.get(user_id, {}))


# 손님 제안은 아직 운영자 자원 풀(장소, 장비 데이터)로 검사한다. 이 계정 ID가 그 풀의 주인이다.
AGENCY_POOL_ID = "1"


def pool_id(sess: "Session") -> str:
    """자원(장소, 장비)과 예약 장부를 읽을 사용자 ID. 손님이면 운영자 풀을 쓴다."""
    return AGENCY_POOL_ID if user_role(sess.user_id) == "customer" else sess.user_id


def new_session(user_id: str) -> "Session":
    """로그인 때와 서버 재시작 뒤 세션을 다시 만들 때 쓰는 한 곳. 손님이면 주최사 ID를 함께 담는다."""
    customer_id = USERS.get(user_id, {}).get("customer_id") if user_role(user_id) == "customer" else None
    return Session(user_id=user_id, customer_id=customer_id)


# ---------- 로그인과 세션 조립 (13차, 마지막 묶음) ----------

def get_session(token: str | None) -> "Session":
    """요청 세션 확인(401). 실제 규칙은 AUTH 서비스가 한다."""
    return AUTH.session(token)


AUTH, REGISTRY = build_auth_service(
    users=USERS, role_of=lambda uid: user_role(uid), verify=CA.verify_password,
    sessions=SESSIONS, session_file=lambda: SESSIONS_FILE, new_session=lambda uid: new_session(uid),
    clock=time.time,
)
REGISTRY.load()
app.include_router(build_auth_router(service=AUTH, view=lambda sess: session_view(sess)))


@app.exception_handler(AuthError)
async def _auth_error(request: Request, exc: AuthError):
    return JSONResponse(status_code=exc.status, content={"detail": exc.detail})


def auth(x_session_token: str | None, *roles: str) -> "Session":
    """요청마다 쓰는 공통 확인: 로그인 여부(401)와 역할(403)을 본다. 실제 확인은 AUTH 서비스가 한다."""
    return AUTH.require(x_session_token, *roles)


def _save_sessions() -> None:
    REGISTRY.save()


PDB.init_db()


SESSION_IDLE_SECONDS = DA_AUTH.SESSION_IDLE_SECONDS


def session_view(sess: Session) -> dict:
    """로그인 화면 정보. 계산은 application.session_view가 하고, 여기서는 계정과 자원 이름만 찾아 넘긴다."""
    role = user_role(sess.user_id)
    return build_session_view(
        sess, USERS[sess.user_id], role,
        equipment_keys=EVENTS.get(sess.user_id, {}).get("equipment", {}).keys(),
        venue_keys=EVENTS.get(sess.user_id, {}).get("venues", {}).keys(),
    )


EVAL_REPORT_BODY = BASE.parent / "experiments" / "week1" / "llm_work" / "eval" / "results" / "report_body.html"


CUSTOMER_STATUS = DA.CUSTOMER_STATUS  # 값의 원천은 domain/accounts.py
CUSTOMER_REPLY = "제안을 접수했습니다. 운영자가 검토한 뒤 연락드리겠습니다."
# 손님 계정이 호출해도 되는 기존 API. 나머지 /api/ 경로는 손님에게 막는다.
CUSTOMER_OK_PATHS = {"/api/login", "/api/logout", "/api/me", "/api/chat", "/api/proposals/upload", "/api/customer/signup", "/api/guest/proposal"}


def customer_view(result: dict) -> dict:
    """손님에게 돌려줄 응답. 실제 규칙은 application.submission.customer_view에 있다."""
    return submission_customer_view(result, CUSTOMER_REPLY)


@app.middleware("http")
async def customer_guard(request, call_next):
    """공통 확인: 손님 세션이 허용 목록 밖의 API를 부르면 403을 돌려준다(운영자 화면과 데이터를 막는다)."""
    path = request.url.path
    if path.startswith("/api/") and path not in CUSTOMER_OK_PATHS and not path.startswith("/api/my/"):
        sess = AUTH.customer_session(request.headers.get("x-session-token") or "")
        if sess is not None:
            return JSONResponse({"detail": "손님 계정으로는 이 기능을 쓸 수 없습니다."}, status_code=403)
    return await call_next(request)


ACCOUNTS = build_account_service(
    users=USERS,
    save_users=lambda: save_users(),
    role_of=lambda uid: user_role(uid),
    pdb=PDB,
    sessions=SESSIONS,
    save_sessions=lambda: _save_sessions(),
    hasher=CA.hash_password,
    verifier=CA.verify_password,
    validate_signup=CA.validate_signup,
    new_customer_record=CA.new_customer_record,
    phone_ok=lambda phone: bool(CA.PHONE_RE.match(phone)),
    min_password=CA.MIN_PASSWORD,
    now_iso=lambda: datetime.datetime.now().isoformat(timespec="minutes"),
    now_sec=lambda: datetime.datetime.now().isoformat(timespec="seconds"),
    now_ts=lambda: time.time(),
)
app.include_router(build_accounts_router(service=ACCOUNTS, auth=auth))


# ---------- 운영 제안 조립 (3차 이전) ----------

def _clear_last_analysis(sess: Session, proposal_id: int) -> None:
    if sess.last_analysis and sess.last_analysis.get("proposal_id") == proposal_id:
        sess.last_analysis = None


PROPOSALS = build_proposal_service(pdb=PDB, events=EVENTS, users=USERS, callsheet=CS.build)
app.include_router(build_proposals_router(service=PROPOSALS, get_session=get_session,
                                          clear_last_analysis=_clear_last_analysis))


@app.exception_handler(ProposalError)
async def _proposal_error(request: Request, exc: ProposalError):
    return JSONResponse(status_code=exc.status, content={"detail": exc.detail})


# ---------- 고객 (주최사) ----------

# ---------- 담당자와 현장 체크리스트 ----------

# ---------- 데모 초기화 ----------

DEMO_SEED = BASE / "data" / "seed" / "events_db.json"
BACKUP_DIR = BASE / "data" / "backup"


def _save_events() -> None:
    """events_db.json을 다시 쓴다. 로컬 단일 사용자 기준이라 잠금은 두지 않는다."""
    EVENTS_FILE.write_text(json.dumps(EVENTS, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


SETTINGS_FILE = BASE / "data" / "settings.json"
DEFAULT_SETTINGS = DS_SETTINGS.DEFAULT_SETTINGS


def load_settings() -> dict:
    """설정 파일을 읽는다(없으면 기본값을 쓴다). 실제 읽기는 SETTINGS 서비스가 한다."""
    return SETTINGS.get()


def build_quote(uid: str, item: dict) -> dict:
    """견적 초안. 계산 규칙은 domain/documents.py, 연결은 DOCUMENTS(서비스)가 한다."""
    return DOCUMENTS.quote_for(uid, item)


REPLY_SYSTEM = """당신은 행사 대행사의 담당자를 돕습니다. 고객에게 보낼 회신 메일 초안을 한국어 존댓말로 씁니다.
규칙:
- 제공된 정보에 없는 날짜, 장소, 금액, 약속을 만들지 마세요.
- 조건 위반이나 부족이 있으면 그 사실을 정중히 알리고, 다른 날짜나 장소를 함께 상의하자고 제안하세요.
- 견적 금액이 '예시 단가'이면 금액을 쓰지 말고 "견적은 내부 확인 후 별도로 안내드리겠습니다"라고 쓰세요.
- 발신자 이름은 '[담당자 이름]'으로 남기세요.
- 첫 줄은 '제목: ...', 그다음 빈 줄, 그다음 본문입니다. 본문은 8문장 이내로 짧게 쓰세요."""


# ---------- 요청 처리 파이프라인 + 로그 ----------

LOG_DIR = BASE / "logs"
LOG_DIR.mkdir(exist_ok=True)
LOG_PATH = LOG_DIR / "requests.jsonl"


@app.post("/api/chat")
def chat(body: ChatIn, request: Request, x_session_token: str | None = Header(default=None)):
    """행사 제안 문의. domain은 event만 받는다."""
    sess = get_session(x_session_token)
    if body.domain != "event":
        raise HTTPException(status_code=400, detail="행사 제안 문의만 받습니다. domain을 event로 보내 주세요.")
    result = SUBMISSION.submit_event_chat(actor_of(sess, request), body.message, uuid.uuid4().hex[:12])
    if user_role(sess.user_id) == "customer":
        result = customer_view(result)
    sess.last_analysis = result
    return result
HITS = MemoryHitLog()  # 미가입 주소별 한도 카운터(메모리). 테스트가 비울 때 쓴다.
SUBMISSION = build_submission_service(
    users=USERS,
    save_users=lambda: save_users(),  # 테스트가 save_users를 바꿔 끼울 수 있도록 호출 시점에 찾는다
    pdb=PDB,
    run_event_request=lambda s, m, r: run_event_request(s, m, r),  # 같은 이유
    make_session=lambda uid: new_session(uid),
    customer_reply=lambda: CUSTOMER_REPLY,  # 상수가 바뀌어도 읽히도록 호출 시점에 찾는다
    login_id_ok=lambda lid: bool(CA.LOGIN_ID_RE.match(lid)),
    min_password=CA.MIN_PASSWORD,
    agency_pool_id=AGENCY_POOL_ID,
    hits=HITS,
)


def actor_of(sess: Session, request: Request | None = None) -> Actor:
    """로그인한 세션에서 제출자 값을 만든다. 손님이면 승인 상태를 함께 담는다."""
    role = user_role(sess.user_id)
    status = USERS.get(sess.user_id, {}).get("status") if role == "customer" else None
    ip = request.client.host if request is not None and request.client else "unknown"
    return Actor(user_id=sess.user_id, role=role, customer_id=sess.customer_id, status=status,
                 pool_user_id=pool_id(sess), session=sess, ip=ip)


@app.exception_handler(SubmissionError)
async def _submission_error(request: Request, exc: SubmissionError):
    return JSONResponse(status_code=exc.status, content={"detail": exc.detail})


@app.exception_handler(AccountError)
async def _account_error(request: Request, exc: AccountError):
    return JSONResponse(status_code=exc.status, content={"detail": exc.detail})


app.include_router(build_router(
    service=SUBMISSION,
    get_session=get_session,
    actor_of=actor_of,
    extract_text=lambda name, data: PF.extract_text(name, data),  # 테스트가 바꿔 끼울 수 있도록 호출 시점에 찾는다
    customer_view=lambda result: customer_view(result),
    is_customer=lambda sess: user_role(sess.user_id) == "customer",
))



# ---------- 운영 문서 조립 (4차 이전) ----------
# 주의: 대시보드의 build_quote는 요청 시점에 DOCUMENTS를 찾으므로, 이 줄 위로 옮겨 import 시점에 부르면 안 된다.

DOCUMENTS = build_document_service(
    pdb=PDB,
    events=EVENTS,
    settings_loader=lambda: load_settings(),
    client=lambda: client,  # 테스트가 client를 바꿔 끼울 수 있도록 호출 시점에 찾는다
    model=lambda: MODEL,
    reply_system=lambda: REPLY_SYSTEM,
    quote_xlsx=lambda item, quote: CS.build_quote_xlsx(item, quote),
    today=lambda: datetime.date.today(),
)
app.include_router(build_documents_router(service=DOCUMENTS, get_session=get_session))


@app.exception_handler(DocumentError)
async def _document_error(request: Request, exc: DocumentError):
    return JSONResponse(status_code=exc.status, content={"detail": exc.detail})


# ---------- 자원 조립 (5차 이전) ----------

RESOURCES = build_resource_service(events=EVENTS, save_events=lambda: _save_events())
app.include_router(build_resources_router(service=RESOURCES, get_session=get_session))


@app.exception_handler(ResourceError)
async def _resource_error(request: Request, exc: ResourceError):
    return JSONResponse(status_code=exc.status, content={"detail": exc.detail})


# ---------- 할 일 조립 (6차 이전) ----------

TASKS = build_task_service(pdb=PDB)
app.include_router(build_tasks_router(service=TASKS, get_session=get_session))


@app.exception_handler(TaskError)
async def _task_error(request: Request, exc: TaskError):
    return JSONResponse(status_code=exc.status, content={"detail": exc.detail})


# ---------- 일정과 검토 대기열 조립 (7차 이전) ----------

SCHEDULE = build_schedule_service(pdb=PDB, events=EVENTS)
app.include_router(build_schedule_router(service=SCHEDULE, get_session=get_session))


# ---------- 설정과 데모 초기화 조립 (8차 이전) ----------

SETTINGS = build_settings_service(
    settings_path=lambda: SETTINGS_FILE,
    backup_dir=lambda: BACKUP_DIR,
    events_file=lambda: EVENTS_FILE,
    db_path=lambda: PDB.DB_PATH,
    seed_file=lambda: DEMO_SEED,
    pdb=PDB,
    events=EVENTS,
    save_events=lambda: _save_events(),
    sessions=SESSIONS,
    stamp=lambda: datetime.datetime.now().strftime("%Y%m%d-%H%M%S"),
)
app.include_router(build_settings_router(service=SETTINGS, get_session=get_session))


@app.exception_handler(SettingsError)
async def _settings_error(request: Request, exc: SettingsError):
    return JSONResponse(status_code=exc.status, content={"detail": exc.detail})


# ---------- 고객 관리 조립 (9차 이전) ----------

CUSTOMERS = build_customer_service(pdb=PDB)
app.include_router(build_customers_router(service=CUSTOMERS, get_session=get_session))


@app.exception_handler(CustomerError)
async def _customer_error(request: Request, exc: CustomerError):
    return JSONResponse(status_code=exc.status, content={"detail": exc.detail})


# ---------- 대시보드와 보고서 조립 (10차 이전) ----------

DASHBOARD = build_dashboard_service(
    pdb=PDB, events=EVENTS,
    quote_for=lambda uid, item: DOCUMENTS.quote_for(uid, item),
    report_xlsx=lambda rows, bookings, eq, tasks: CS.build_report_xlsx(rows, bookings, eq, tasks),
    today=lambda: datetime.date.today(),
)
app.include_router(build_dashboard_router(service=DASHBOARD, get_session=get_session))


# ---------- 대화 세션 상태 (11차 이전) ----------

app.include_router(build_session_state_router(
    get_session=get_session, session_view=session_view,
    last_analysis=SS.last_analysis, reset_conversation=SS.reset_conversation,
))


# ---------- 평가표 화면 (12차 이전) ----------

EVALUATION = build_evaluation_service(body_path=lambda: EVAL_REPORT_BODY)
app.include_router(build_evaluation_router(service=EVALUATION, auth=auth))


@app.exception_handler(EvaluationPageError)
async def _evaluation_page_error(request: Request, exc: EvaluationPageError):
    return JSONResponse(status_code=exc.status, content={"detail": exc.detail})



# ---------- 행사 제안 분석 조립 (IT 삭제 후 마지막으로 남은 LLM 흐름) ----------

EVENT_ANALYSIS = build_event_analysis(
    client=lambda: client,  # 테스트가 client를 바꿔 끼울 수 있도록 호출 시점에 찾는다
    model=lambda: MODEL,
    resources=EventsResourceBook(EVENTS, lambda: _save_events()),
    ledger=PdbBookingLedger(PDB),
    log_path=lambda: LOG_PATH,
    config_parts=dict(
        classify_system=EVENT_CLASSIFY_SYSTEM, extract_system=EVENT_EXTRACT_SYSTEM, plan_system=EVENT_PLAN_SYSTEM,
        chat_system=EVENT_CHAT_SYSTEM, tools=EVENT_TOOLS, classify_schema=EVENT_CLASSIFY_SCHEMA,
        extract_schema=EVENT_EXTRACT_SCHEMA, plan_schema=EVENT_PLAN_SCHEMA,
    ),
    pool_of=lambda sess: pool_id(sess),
    view=lambda sess: session_view(sess),
)


def run_event_request(sess, message: str, request_id: str) -> dict:
    """행사 제안 분석 한 건. 실제 흐름은 EVENT_ANALYSIS(application/event_analysis.py)가 한다."""
    return EVENT_ANALYSIS.analyze(sess, message, request_id)


# ---------- 화면 파일 라우트 ----------

app.include_router(build_pages_router(out=FRONTEND_OUT))
