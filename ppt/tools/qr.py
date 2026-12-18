#!/usr/bin/env python3
"""QR 코드 SVG: 시연 주소를 마지막 장에 넣어 청중이 휴대폰으로 바로 열게 한다. (venv의 qrcode)

  venv/bin/python ppt/tools/qr.py https://afterbell.jsangho.cloud/console out.svg
  venv/bin/python ppt/tools/qr.py <주소> out.svg --color "#12161C" --bg "#F5F3EE" --size 320

공개해도 되는 주소만 넣는다(로그인 주소, 비밀번호가 붙은 주소는 넣지 않는다).
"""
import argparse
from pathlib import Path


def qr_svg(url: str, size: int = 320, color: str = "#000000", bg: str = "#ffffff") -> str:
    import qrcode
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=2)
    q.add_data(url); q.make(fit=True)
    m = q.get_matrix(); n = len(m)
    path = "".join(f"M{x},{y}h1v1h-1z" for y, row in enumerate(m) for x, on in enumerate(row) if on)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 {n} {n}" shape-rendering="crispEdges">'
            f'<rect width="{n}" height="{n}" fill="{bg}"/><path d="{path}" fill="{color}"/></svg>')


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url"); ap.add_argument("out")
    ap.add_argument("--size", type=int, default=320); ap.add_argument("--color", default="#000000"); ap.add_argument("--bg", default="#ffffff")
    a = ap.parse_args()
    if "@" in a.url.split("//", 1)[-1].split("/", 1)[0]:
        raise SystemExit("주소에 사용자·비밀번호가 붙어 있음: 넣지 않는다")
    Path(a.out).write_text(qr_svg(a.url, a.size, a.color, a.bg), encoding="utf-8")
    print(a.out)
