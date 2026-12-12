"""배포 확인용 작은 웹 서버. 표준 라이브러리만 쓴다.

GitHub Actions가 서버에서 `docker compose up -d --build`를 돌리면
이 컨테이너가 새로 만들어지고, 화면에 커밋과 배포 시각이 바뀌어 보인다.
"""

import html
import json
import os
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KST = timezone(timedelta(hours=9))
STARTED = datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST")
COMMIT = os.environ.get("GIT_COMMIT", "unknown")
MESSAGE = os.environ.get("GIT_MESSAGE", "")

PAGE = """<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>jsangho_fde 배포 확인</title>
<style>
  body {{ font-family: system-ui, sans-serif; max-width: 40rem; margin: 4rem auto; padding: 0 1rem; line-height: 1.6; }}
  dt {{ font-weight: 600; margin-top: 1rem; }}
  code {{ background: #f2f2f2; padding: 0.1rem 0.35rem; border-radius: 4px; }}
</style>
</head>
<body>
<h1>배포 성공</h1>
<p>GitHub Actions가 master에 push된 코드를 이 서버에 배포했습니다.</p>
<dl>
  <dt>커밋</dt><dd><code>{commit}</code> {message}</dd>
  <dt>컨테이너 시작 시각</dt><dd>{started}</dd>
</dl>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            body = json.dumps({"status": "ok", "commit": COMMIT}).encode()
            ctype = "application/json"
        else:
            body = PAGE.format(
                commit=html.escape(COMMIT[:7]),
                message=html.escape(MESSAGE),
                started=STARTED,
            ).encode()
            ctype = "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} {fmt % args}", flush=True)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
