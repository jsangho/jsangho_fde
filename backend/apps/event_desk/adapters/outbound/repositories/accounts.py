"""손님 계정 어댑터: 사용자 장부, 제안 기록, 세션 표를 포트 모양으로 감싼다."""

from typing import Callable

from apps.event_desk.adapters.outbound.repositories import proposals_db as PDB


class JsonAccountBook:
    def __init__(self, users: dict, save: Callable[[], None], role_of: Callable[[str], str]):
        self._users = users
        self._save = save
        self._role_of = role_of

    def get(self, uid):
        return self._users.get(uid)

    def ids(self):
        return set(self._users)

    def put(self, uid, rec):
        self._users[uid] = rec

    def role(self, uid):
        return self._role_of(uid)

    def customer_accounts(self):
        return [(u, r) for u, r in self._users.items() if self._role_of(u) == "customer" and r.get("kind") != "guest"]

    def pending_customers(self):
        return [(u, r) for u, r in self._users.items() if self._role_of(u) == "customer" and r.get("status") == "pending"]

    def guest_accounts(self):
        return [(u, r) for u, r in self._users.items() if self._role_of(u) == "customer" and r.get("kind") == "guest"]

    def set_fields(self, uid, fields):
        self._users[uid].update(fields)

    def add_notice(self, uid, text, at, keep):
        items = self._users[uid].setdefault("notices", [])
        items.append({"text": text, "at": at, "read": False})
        del items[:-keep]  # 최근 keep건만 보관

    def mark_notices_read(self, uid):
        for n in self._users[uid].get("notices", []):
            n["read"] = True

    def remove(self, uid):
        self._users.pop(uid, None)

    def save(self):
        self._save()


class SqlProposalLinks:
    def __init__(self, pdb=PDB):
        self._pdb = pdb

    def list_for_customer(self, customer_id):
        return self._pdb.list_for_customer(customer_id)

    def get_for_customer(self, customer_id, proposal_id):
        return self._pdb.get_for_customer(customer_id, proposal_id)

    def cancel_for_customer(self, customer_id, proposal_id):
        return self._pdb.cancel_for_customer(customer_id, proposal_id)

    def customer_notices(self, proposal_id):
        return self._pdb.customer_notices(proposal_id)

    def detach_owner(self, customer_id):
        return self._pdb.detach_owner(customer_id)

    def last_activity(self, customer_id):
        return self._pdb.last_activity(customer_id)


class SessionTableAdapter:
    def __init__(self, sessions: dict, save_sessions: Callable[[], None]):
        self._sessions = sessions
        self._save = save_sessions

    def drop_user(self, uid, keep_token=None):
        for token in [k for k, v in self._sessions.items() if v.user_id == uid and k != keep_token]:
            self._sessions.pop(token, None)
        self._save()
