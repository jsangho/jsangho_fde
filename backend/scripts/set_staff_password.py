"""운영자 계정의 비밀번호를 정한다. 비밀번호는 화면에 나타나지 않고, 해시로만 users_db.json에 저장된다.

실행(사용자가 직접 터미널에서): venv/bin/python it_web/set_staff_password.py 1
다시 실행하면 비밀번호를 바꾼다. 손님 계정에는 쓰지 않는다.
"""

import getpass
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent
sys.path.insert(0, str(BACKEND))
from apps.event_desk.adapters.outbound.repositories import customer_auth as CA  # noqa: E402

USERS_FILE = BACKEND / "data" / "users_db.json"


def main() -> int:
    if len(sys.argv) != 2:
        print("사용법: venv/bin/python it_web/set_staff_password.py <운영자 ID>")
        return 2
    user_id = sys.argv[1].strip()
    users = json.loads(USERS_FILE.read_text(encoding="utf-8"))
    if user_id not in users:
        print("등록되지 않은 ID입니다.")
        return 1
    if users[user_id].get("role", "staff") != "staff":
        print("운영자 계정이 아닙니다. 손님 계정은 가입 화면에서 만듭니다.")
        return 1
    pw1 = getpass.getpass("새 비밀번호(8자 이상): ")
    pw2 = getpass.getpass("한 번 더 입력: ")
    if pw1 != pw2:
        print("두 입력이 다릅니다. 아무것도 바꾸지 않았습니다.")
        return 1
    if len(pw1) < CA.MIN_PASSWORD:
        print(f"비밀번호는 {CA.MIN_PASSWORD}자 이상이어야 합니다.")
        return 1
    users[user_id]["password_hash"] = CA.hash_password(pw1)
    tmp = USERS_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(users, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, USERS_FILE)
    print(f"운영자 {user_id}의 비밀번호를 설정했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
