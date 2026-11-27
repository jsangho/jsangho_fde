"""운영 제안 어댑터: 제안 기록과 예약 장부(proposals_db), 자원 목록(EVENTS), 손님 계정 목록(USERS)을 포트 모양으로 감싼다."""


class PdbProposalBook:
    def __init__(self, pdb):
        self._pdb = pdb

    def list_for_user(self, uid, status, q):
        return self._pdb.list_for_user(uid, status, q)

    def get_for_user(self, uid, pid):
        return self._pdb.get_for_user(uid, pid)

    def delete_for_user(self, uid, pid):
        return self._pdb.delete_for_user(uid, pid)

    def set_status(self, uid, pid, status):
        return self._pdb.set_status(uid, pid, status)

    def set_assignee(self, uid, pid, name):
        return self._pdb.set_assignee(uid, pid, name)

    def add_note(self, uid, pid, text, to_customer):
        return self._pdb.add_note(uid, pid, text, to_customer=to_customer)

    def set_discount(self, uid, pid, percent):
        return self._pdb.set_discount(uid, pid, percent)

    def set_proposal_customer(self, uid, pid, customer_id):
        return self._pdb.set_proposal_customer(uid, pid, customer_id)


class PdbBookingLedger:
    def __init__(self, pdb):
        self._pdb = pdb

    def book(self, uid, pid, venue, date):
        self._pdb.book(uid, pid, venue, date)

    def unbook(self, uid, pid):
        self._pdb.unbook(uid, pid)

    def release_equipment(self, uid, pid):
        self._pdb.release_equipment(uid, pid)

    def set_equipment(self, uid, pid, requests):
        self._pdb.set_equipment(uid, pid, requests)

    def equipment_reserved(self, uid, name, date, exclude_pid):
        return self._pdb.equipment_reserved(uid, name, date, exclude_pid)

    def booking_for(self, uid, venue, date):
        return self._pdb.booking_for(uid, venue, date)

    def list_bookings(self, uid):
        return self._pdb.list_bookings(uid)

    def list_equipment_bookings(self, uid):
        return self._pdb.list_equipment_bookings(uid)


class EventsCatalog:
    """events 딕셔너리는 app.EVENTS와 같은 객체다(데모 초기화도 같은 객체를 고친다)."""

    def __init__(self, events: dict):
        self._events = events

    def venue_booked_dates(self, uid):
        return {name: list(v.get("booked_dates", [])) for name, v in self._events[uid]["venues"].items()}

    def equipment_available(self, uid):
        return {name: v["available"] for name, v in self._events[uid]["equipment"].items()}

    def venue_prices(self, uid):
        return {name: {"day_price": v.get("day_price"), "price_is_sample": v.get("price_is_sample")}
                for name, v in self._events[uid]["venues"].items()}

    def equipment_prices(self, uid):
        return {name: {"unit_price": v.get("unit_price"), "price_is_sample": v.get("price_is_sample")}
                for name, v in self._events[uid]["equipment"].items()}


class UsersOwnerDirectory:
    def __init__(self, users: dict):
        self._users = users

    def accounts_by_customer(self):
        return {u.get("customer_id"): u for u in self._users.values() if u.get("role") == "customer"}


class EventsResourceBook:
    """자원 장부. events는 app.EVENTS와 같은 객체이고, save_events는 파일 쓰기를 호출 시점에 찾는다."""

    def __init__(self, events: dict, save_events):
        self._events = events
        self._save_events = save_events

    def venues(self, uid):
        return self._events[uid]["venues"]

    def equipment(self, uid):
        return self._events[uid]["equipment"]

    def put_venue(self, uid, name, record):
        self._events[uid]["venues"][name] = record

    def update_venue(self, uid, name, fields):
        self._events[uid]["venues"][name].update(fields)

    def put_equipment(self, uid, name, record):
        self._events[uid]["equipment"][name] = record

    def update_equipment(self, uid, name, fields):
        self._events[uid]["equipment"][name].update(fields)

    def save(self):
        self._save_events()


class PdbTaskStore:
    def __init__(self, pdb):
        self._pdb = pdb

    def ensure_default(self, uid, pid, due):
        self._pdb.ensure_default_checklist(uid, pid, due)

    def checklist_for(self, uid, pid):
        return self._pdb.checklist_for(uid, pid)

    def add_item(self, uid, pid, text, owner, due):
        return self._pdb.add_checklist_item(uid, pid, text, owner, due)

    def update_item(self, uid, item_id, done, owner, due):
        return self._pdb.update_checklist_item(uid, item_id, done, owner, due)

    def delete_item(self, uid, item_id):
        return self._pdb.delete_checklist_item(uid, item_id)

    def open_tasks(self, uid):
        return self._pdb.open_tasks(uid)

    def list_staff(self, uid):
        return self._pdb.list_staff(uid)

    def add_staff(self, uid, name, role):
        self._pdb.add_staff(uid, name, role)

    def delete_staff(self, uid, staff_id):
        return self._pdb.delete_staff(uid, staff_id)


class PdbCustomerBook:
    def __init__(self, pdb):
        self._pdb = pdb

    def list_customers(self, uid):
        return self._pdb.list_customers(uid)

    def create_customer(self, uid, name, contact, email, note):
        return self._pdb.create_customer(uid, name, contact, email, note)

    def get_customer(self, uid, customer_id):
        return self._pdb.get_customer(uid, customer_id)

    def update_customer(self, uid, customer_id, name, contact, email, note):
        return self._pdb.update_customer(uid, customer_id, name, contact, email, note)
