"""시연 되돌리기: 지급·승인·발송 멈춤·보류 기록만 백업 폴더로 옮긴다. 리허설 뒤에 쓴다.

    docker exec hwzbx-order-api python reset_demo.py          # 옮길 파일만 보여 준다
    docker exec hwzbx-order-api python reset_demo.py --yes    # 실제로 옮긴다

주문·결제·이벤트 기록, Zabbix 데이터, 상담원 명단, 숨긴 장애 목록은 건드리지 않는다.
백업은 기록 폴더의 demo_backup/<시각>/ 에 남으므로 되돌릴 수 있다(파일을 다시 옮기면 된다).
"""
import shutil
import sys

import common as C

FILES = ("rewards.jsonl", "approvals.jsonl", "cancels.jsonl", "holds.jsonl", "exclusions.jsonl")


def main(yes: bool) -> list[str]:
    d = C.data_dir()
    found = [f for f in FILES if (d / f).exists()]
    if not found:
        print("지울 지급 기록이 없다.")
        return []
    if not yes:
        print("옮길 파일:", ", ".join(found), "(실제로 옮기려면 --yes)")
        return found
    base = d / "demo_backup" / C.now().strftime("%Y%m%d-%H%M%S")
    dest, n = base, 1
    while dest.exists():  # 같은 초에 두 번 돌려도 앞 백업을 덮지 않는다
        n += 1
        dest = base.with_name(f"{base.name}-{n}")
    dest.mkdir(parents=True)
    for f in found:
        shutil.move(str(d / f), str(dest / f))
    print("옮겼다:", ", ".join(found), "→", dest)
    return found


if __name__ == "__main__":
    main("--yes" in sys.argv)
