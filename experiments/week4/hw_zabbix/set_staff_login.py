"""공개 주소 운영팀 로그인(/staff) 비밀번호를 해시로 저장한다. 비밀번호는 표준 입력으로 받고 출력하지 않는다.

사용(서버): cat ~/afterbell_staff_password | docker exec -i hwzbx-order-api python set_staff_login.py
"""
import json
import os
import sys

import common as C
from console_api import pin_hash

pw = sys.stdin.read().strip()
if len(pw) < 12:
    sys.exit("비밀번호가 너무 짧아요(12자 이상).")
salt = os.urandom(16).hex()
path = C.data_dir() / "staff_login.json"
path.write_text(json.dumps({"user": "staff", "salt": salt, "hash": pin_hash(pw, salt)}))
os.chmod(path, 0o600)
print("저장했어요:", path)
