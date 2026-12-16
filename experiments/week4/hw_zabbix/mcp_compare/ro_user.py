"""MCP 비교용 읽기 전용 Zabbix 사용자와 API 토큰을 만들고 지운다 (주문 API 컨테이너 안에서, 관리자 토큰으로).

    ssh hermes 'docker exec -i hwzbx-order-api python - create' < ro_user.py > 토큰파일   # 토큰만 표준 출력
    ssh hermes 'docker exec -i hwzbx-order-api python - delete' < ro_user.py

- 사용자 그룹 mcp-compare-ro: 호스트 그룹 Delivery에 읽기(2)만. 사용자 mcp-compare: 역할 "User role"(쓰기 불가).
- 비밀번호는 무작위로 만들고 어디에도 남기지 않는다(토큰으로만 쓴다). 토큰 값은 표준 출력으로만 내보낸다.
- 서버에 파일로 남기지 않는다(stdin으로 실행).
"""
import os
import secrets
import sys

import httpx

URL = os.environ.get("ZABBIX_URL", "http://zabbix-web:8080/api_jsonrpc.php")
ADMIN = open(os.environ.get("ZABBIX_TOKEN_FILE", "/data/zabbix_token")).read().strip()
NAME, GROUP = "mcp-compare", "mcp-compare-ro"


def call(method, params):
    r = httpx.post(URL, json={"jsonrpc": "2.0", "method": method, "params": params, "id": 1},
                   headers={"Authorization": f"Bearer {ADMIN}"}, timeout=20).json()
    if "error" in r:
        raise SystemExit(f"{method} 실패: {r['error'].get('data') or r['error']}")
    return r["result"]


def delete():
    for t in call("token.get", {"filter": {"name": [NAME]}, "output": ["tokenid"]}):
        call("token.delete", [t["tokenid"]])
    for u in call("user.get", {"filter": {"username": [NAME]}, "output": ["userid"]}):
        call("user.delete", [u["userid"]])
    for g in call("usergroup.get", {"filter": {"name": [GROUP]}, "output": ["usrgrpid"]}):
        call("usergroup.delete", [g["usrgrpid"]])


def create():
    delete()
    gid = call("hostgroup.get", {"filter": {"name": ["Delivery"]}, "output": ["groupid"]})[0]["groupid"]
    role = call("role.get", {"filter": {"name": ["User role"]}, "output": ["roleid"]})[0]["roleid"]
    ug = call("usergroup.create", {"name": GROUP, "hostgroup_rights": [{"id": gid, "permission": 2}]})["usrgrpids"][0]
    uid = call("user.create", {"username": NAME, "passwd": secrets.token_urlsafe(24), "roleid": role,
                               "usrgrps": [{"usrgrpid": ug}]})["userids"][0]
    tid = call("token.create", {"name": NAME, "userid": uid})["tokenids"][0]
    print(call("token.generate", [tid])[0]["token"])


{"create": create, "delete": delete}[sys.argv[1]]()
if sys.argv[1] == "delete":
    print("지움: 토큰, 사용자, 사용자 그룹", file=sys.stderr)
