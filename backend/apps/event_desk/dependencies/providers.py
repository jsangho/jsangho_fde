"""프로바이더(조립): 어댑터를 포트에 연결해 서비스를 만든다. 이 파일만 구체 구현을 안다."""

import time
from apps.event_desk.adapters.outbound.repositories.stores import EventAnalyzer, JsonUserStore, MemoryHitLog, MemoryQuotaGate, SqlProposalStore
from apps.event_desk.app.use_cases.interactor.submission import SubmissionService

def build_submission_service(*, users: dict, save_users, pdb, run_event_request, make_session,
                             customer_reply, login_id_ok, min_password: int,
                             agency_pool_id: str, hits=None, quota=None) -> SubmissionService:
    """save_users와 run_event_request는 호출하는 쪽에서 lambda로 넘긴다(테스트가 나중에 바꿔 끼울 수 있도록)."""
    return SubmissionService(
        users=JsonUserStore(users, save_users),
        proposals=SqlProposalStore(pdb),
        hits=hits or MemoryHitLog(),
        quota=quota or MemoryQuotaGate(),
        analyzer=EventAnalyzer(run_event_request, make_session),
        customer_reply=customer_reply,
        login_id_ok=login_id_ok,
        min_password=min_password,
        agency_pool_id=agency_pool_id,
        clock=time.time,
    )

def build_account_service(*, users: dict, save_users, role_of, pdb, sessions: dict, save_sessions,
                          hasher, verifier, validate_signup, new_customer_record, phone_ok, min_password,
                          now_iso, now_sec, now_ts):
    """손님 계정 서비스 조립. save_users, save_sessions, role_of는 호출 시점에 찾도록 람다로 넘긴다."""
    from apps.event_desk.adapters.outbound.repositories.accounts import JsonAccountBook, SessionTableAdapter, SqlProposalLinks
    from apps.event_desk.app.use_cases.interactor.accounts import AccountService

    return AccountService(
        book=JsonAccountBook(users, save_users, role_of),
        links=SqlProposalLinks(pdb),
        sessions=SessionTableAdapter(sessions, save_sessions),
        hasher=hasher, verifier=verifier, validate_signup=validate_signup,
        new_customer_record=new_customer_record, phone_ok=phone_ok, min_password=min_password,
        now_iso=now_iso, now_sec=now_sec, now_ts=now_ts,
    )

def build_proposal_service(*, pdb, events: dict, users: dict, callsheet):
    """운영 제안 서비스 조립. events와 users는 app의 같은 객체를 넘긴다."""
    from apps.event_desk.adapters.outbound.repositories.proposals import EventsCatalog, PdbBookingLedger, PdbProposalBook, UsersOwnerDirectory
    from apps.event_desk.app.use_cases.interactor.proposals import ProposalService

    return ProposalService(
        book=PdbProposalBook(pdb),
        ledger=PdbBookingLedger(pdb),
        catalog=EventsCatalog(events),
        owners=UsersOwnerDirectory(users),
        callsheet=callsheet,
    )

def build_document_service(*, pdb, events: dict, settings_loader, client, model, reply_system, quote_xlsx, today):
    """운영 문서 서비스 조립. client, model, reply_system, settings_loader는 호출 시점에 찾도록 넘긴다."""
    from apps.event_desk.adapters.outbound.repositories.documents import AnthropicDrafter, PdbCustomers, SettingsFile
    from apps.event_desk.adapters.outbound.repositories.proposals import EventsCatalog, PdbBookingLedger, PdbProposalBook
    from apps.event_desk.app.use_cases.interactor.documents import DocumentService

    return DocumentService(
        book=PdbProposalBook(pdb),
        ledger=PdbBookingLedger(pdb),
        catalog=EventsCatalog(events),
        customers=PdbCustomers(pdb),
        settings=SettingsFile(settings_loader),
        drafter=AnthropicDrafter(client, model, reply_system),
        quote_xlsx=quote_xlsx,
        today=today,
    )

def build_resource_service(*, events: dict, save_events):
    """자원 서비스 조립. save_events는 호출 시점에 찾도록 람다로 넘긴다."""
    from apps.event_desk.adapters.outbound.repositories.proposals import EventsResourceBook
    from apps.event_desk.app.use_cases.interactor.resources import ResourceService

    return ResourceService(EventsResourceBook(events, save_events))

def build_task_service(*, pdb):
    from apps.event_desk.adapters.outbound.repositories.proposals import PdbBookingLedger, PdbProposalBook, PdbTaskStore
    from apps.event_desk.app.use_cases.interactor.tasks import TaskService

    return TaskService(book=PdbProposalBook(pdb), ledger=PdbBookingLedger(pdb), store=PdbTaskStore(pdb))

def build_schedule_service(*, pdb, events: dict):
    from apps.event_desk.adapters.outbound.repositories.proposals import EventsResourceBook, PdbBookingLedger, PdbProposalBook
    from apps.event_desk.app.use_cases.interactor.schedule import ScheduleService

    return ScheduleService(book=PdbProposalBook(pdb), ledger=PdbBookingLedger(pdb),
                           resources=EventsResourceBook(events, lambda: None))

def build_settings_service(*, settings_path, backup_dir, events_file, db_path, seed_file, pdb, events, save_events, sessions, stamp):
    """설정과 데모 초기화 서비스 조립. 모든 경로와 객체는 호출 시점에 찾도록 람다로 넘긴다."""
    from apps.event_desk.adapters.outbound.repositories.settings import DemoFiles, SettingsFile
    from apps.event_desk.app.use_cases.interactor.settings import SettingsService

    return SettingsService(
        settings=SettingsFile(settings_path),
        demo=DemoFiles(backup_dir=backup_dir, events_file=events_file, db_path=db_path, seed_file=seed_file,
                       pdb=pdb, events=events, save_events=save_events, sessions=sessions),
        stamp=stamp,
    )

def build_customer_service(*, pdb):
    from apps.event_desk.adapters.outbound.repositories.proposals import PdbCustomerBook
    from apps.event_desk.app.use_cases.interactor.customers import CustomerService

    return CustomerService(PdbCustomerBook(pdb))

def build_dashboard_service(*, pdb, events: dict, quote_for, report_xlsx, today):
    from apps.event_desk.adapters.outbound.repositories.proposals import EventsResourceBook, PdbBookingLedger, PdbCustomerBook, PdbProposalBook, PdbTaskStore
    from apps.event_desk.app.use_cases.interactor.dashboard import DashboardService

    return DashboardService(
        book=PdbProposalBook(pdb), ledger=PdbBookingLedger(pdb),
        resources=EventsResourceBook(events, lambda: None), tasks=PdbTaskStore(pdb),
        customers=PdbCustomerBook(pdb), quote_for=quote_for, report_xlsx=report_xlsx, today=today,
    )

def build_evaluation_service(*, body_path):
    from apps.event_desk.adapters.outbound.repositories.evaluation import EvaluationFiles
    from apps.event_desk.app.use_cases.interactor.evaluation_page import EvaluationPageService

    return EvaluationPageService(EvaluationFiles(body_path))

def build_auth_service(*, users: dict, role_of, verify, sessions: dict, session_file, new_session, clock):
    from apps.event_desk.adapters.outbound.repositories.accounts import JsonAccountBook
    from apps.event_desk.adapters.outbound.repositories.auth import CustomerLoginGuard, SessionRegistryAdapter
    from apps.event_desk.app.use_cases.interactor.auth import AuthService

    registry = SessionRegistryAdapter(sessions, session_file, new_session, lambda uid: uid in users)
    return AuthService(book=JsonAccountBook(users, lambda: None, role_of), guard=CustomerLoginGuard(),
                       registry=registry, verify=verify, clock=clock), registry

def build_event_analysis(*, client, model, resources, ledger, log_path, config_parts, pool_of, view):
    """행사 제안 분석 서비스 조립. client, model, log_path, pool_of, view는 호출 시점에 찾도록 넘긴다.
    config_parts: 지시문과 도구·스키마 자료(adapters/llm)."""
    from apps.event_desk.adapters.outbound.repositories.llm.gateway import AnthropicGateway
    from apps.event_desk.adapters.outbound.repositories.request_log import JsonlRequestLog
    from apps.event_desk.app.use_cases.interactor.event_analysis import EventAnalysis, EventConfig

    cfg = EventConfig(**config_parts)
    return EventAnalysis(
        llm=AnthropicGateway(client, model),
        resources=resources,
        ledger=ledger,
        log=JsonlRequestLog(log_path),
        config=cfg,
        pool_of=pool_of,
        view=view,
    )
