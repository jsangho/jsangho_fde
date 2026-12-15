"""상담원 명단에 한 명을 넣는다 (T2 승인용 PIN). 컨테이너 안에서 실행한다.

    docker exec hwzbx-order-api python add_staff.py 김상담 --pin-file /data/pin_김상담
PIN(6자리)은 화면에 찍지 않고 --pin-file(권한 0600)에만 쓴다. 같은 이름이 있으면 PIN을 새로 만든다.
"""
import argparse
import json
import os
import secrets

import common as C
from console_api import pin_hash

ap = argparse.ArgumentParser()
ap.add_argument("name")
ap.add_argument("--pin-file", required=True)
a = ap.parse_args()
pin = f"{secrets.randbelow(10**6):06d}"
salt = secrets.token_hex(16)
f = C.data_dir() / "staff.json"
staff = [s for s in (json.loads(f.read_text(encoding="utf-8")) if f.exists() else []) if s["name"] != a.name]
staff.append({"name": a.name, "salt": salt, "pin_hash": pin_hash(pin, salt)})
f.write_text(json.dumps(staff, ensure_ascii=False, indent=2), encoding="utf-8")
os.chmod(f, 0o600)
fd = os.open(a.pin_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w") as out:
    out.write(pin + "\n")
print(f"상담원 {a.name}을(를) 넣었다. PIN은 {a.pin_file}에 있다.")
