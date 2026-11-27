"""설정과 데모 초기화 유스케이스. 파일과 DB를 직접 건드리지 않고 포트만 부른다.
데모 초기화 순서는 기존 app.py와 같다: 백업, 제안 DB 비우기, 자원 되돌리기, 설정 되돌리기, 마지막 분석 비우기."""

from typing import Callable

from apps.event_desk.domain.entities import settings as DS
from apps.event_desk.app.ports.outbound.repository import DemoStore, SettingsStore


class SettingsError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


class SettingsService:
    def __init__(self, *, settings: SettingsStore, demo: DemoStore, stamp: Callable[[], str]):
        self._settings = settings
        self._demo = demo
        self._stamp = stamp

    def get(self) -> dict:
        return self._settings.load()

    def put(self, vat_percent: float) -> dict:
        msg = DS.vat_error(vat_percent)
        if msg:
            raise SettingsError(400, msg)
        self._settings.save_vat(vat_percent)
        return self._settings.load()

    def reset_demo(self, confirm: str) -> dict:
        if not DS.demo_confirmed(confirm):
            raise SettingsError(400, "확인 문구를 정확히 입력해 주세요: 초기화")
        stamp = self._stamp()
        self._demo.backup(stamp)
        self._demo.reset_proposals()
        self._demo.reload_resources()
        self._settings.reset()
        self._demo.clear_last_analyses()
        return {"ok": True, "backup": stamp}
