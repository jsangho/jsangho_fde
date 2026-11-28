"""3단계: 검색 데모 로컬 서버 (표준 라이브러리만 사용).

- GET /                       search_demo.html
- GET /api/search?q=...&k=5   vector_search 결과 (JSON)
- GET /api/questions          test_questions.json
- GET /api/chunks             DB의 청크 전체 (JSON)

실행: venv/bin/python experiments/week2/RAG/search/server.py  (기본 주소 http://127.0.0.1:8765)
"""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import search  # noqa: E402  (모델과 컬렉션은 첫 요청 때 읽는다)

HOST = "127.0.0.1"
PORT = 8765


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: bytes, ctype: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")  # 파일로 연 화면도 요청할 수 있게
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, obj) -> None:
        self._send(status, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self) -> None:  # noqa: N802
        url = urlparse(self.path)
        if url.path in ("/", "/index.html", "/search_demo.html"):
            body = (HERE / "search_demo.html").read_bytes()
            return self._send(200, body, "text/html; charset=utf-8")

        if url.path == "/api/search":
            qs = parse_qs(url.query)
            q = (qs.get("q", [""])[0]).strip()
            try:
                k = int(qs.get("k", ["5"])[0])
            except ValueError:
                return self._json(400, {"detail": "k는 정수여야 합니다."})
            if not q:
                return self._json(400, {"detail": "검색어가 비어 있습니다."})
            return self._json(200, {"query": q, "k": k, "results": search.vector_search(q, k)})

        if url.path == "/api/questions":
            data = (HERE / "test_questions.json").read_bytes()
            return self._send(200, data, "application/json; charset=utf-8")

        if url.path == "/api/chunks":
            return self._json(200, {"chunks": search.all_chunks()})

        return self._json(404, {"detail": "없는 경로입니다."})

    def log_message(self, fmt, *args) -> None:  # 콘솔을 조용하게
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"검색 데모: http://{HOST}:{PORT}  (Ctrl+C로 종료)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
