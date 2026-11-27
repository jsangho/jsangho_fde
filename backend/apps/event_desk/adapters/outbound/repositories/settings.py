"""설정 파일과 데모 초기화 쓰기 어댑터. 경로와 객체는 app의 전역값을 호출 시점에 찾는다(테스트가 바꿔 끼울 수 있도록)."""

import json
import shutil
from typing import Callable

from apps.event_desk.domain.entities import settings as DS


class SettingsFile:
    def __init__(self, path: Callable):
        self._path = path

    def load(self):
        p = self._path()
        if not p.exists():
            p.write_text(json.dumps(DS.DEFAULT_SETTINGS, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        try:
            return {**DS.DEFAULT_SETTINGS, **json.loads(p.read_text(encoding="utf-8"))}
        except (ValueError, OSError):
            return dict(DS.DEFAULT_SETTINGS)

    def save_vat(self, vat_percent):
        self._path().write_text(json.dumps({"vat_percent": vat_percent}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def reset(self):
        self._path().write_text(json.dumps(DS.DEFAULT_SETTINGS, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class DemoFiles:
    def __init__(self, *, backup_dir: Callable, events_file: Callable, db_path: Callable, seed_file: Callable,
                 pdb, events: dict, save_events: Callable, sessions: dict):
        self._backup_dir = backup_dir
        self._events_file = events_file
        self._db_path = db_path
        self._seed_file = seed_file
        self._pdb = pdb
        self._events = events
        self._save_events = save_events
        self._sessions = sessions

    def backup(self, stamp):
        d = self._backup_dir()
        d.mkdir(parents=True, exist_ok=True)
        if self._db_path().exists():
            shutil.copy2(self._db_path(), d / f"proposals-{stamp}.db")
        shutil.copy2(self._events_file(), d / f"events_db-{stamp}.json")

    def reset_proposals(self):
        self._pdb.reset_all()

    def reload_resources(self):
        seed = json.loads(self._seed_file().read_text(encoding="utf-8"))
        self._events.clear()
        self._events.update(seed)
        self._save_events()

    def clear_last_analyses(self):
        for sess in self._sessions.values():
            sess.last_analysis = None
