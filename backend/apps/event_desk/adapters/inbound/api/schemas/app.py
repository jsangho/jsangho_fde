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

class ChatIn(BaseModel):
    message: str
    domain: str = "event"  # 행사 제안만 받는다(IT 문의는 삭제됨)
