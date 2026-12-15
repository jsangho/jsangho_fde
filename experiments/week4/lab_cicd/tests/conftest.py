"""pytest 공통 준비 · 테스트마다 저장소를 시드 상태로 되돌린다"""
import pytest
from fastapi.testclient import TestClient

from app.main import app, reset_db


@pytest.fixture
def client():
    reset_db()
    return TestClient(app)
