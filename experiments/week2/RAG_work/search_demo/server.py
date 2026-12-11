"""검색 데모 로컬 서버. 표준 라이브러리만 쓴다.

- GET /                      search_demo.html
- GET /api/questions         test_questions.json
- GET /api/search?q=&k=      vector_search(q, k) 결과 (k는 1~10)
- GET /api/chunks            DB의 청크 전체 (chunk_id 순)

유사도 threshold는 화면에서 거른다(서버는 항상 k개를 돌려준다).

실행(프로젝트 venv):
    venv/bin/python experiments/week2/RAG_work/search_demo/server.py
    → http://127.0.0.1:8765
"""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from search import get_collection, get_model, vector_search  # noqa: E402

PAGE = HERE / "search_demo.html"
QUESTIONS = HERE / "test_questions.json"
HOST, PORT = "127.0.0.1", 8765
K_MIN, K_MAX = 1, 10


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self) -> None:
        url = urlparse(self.path)
        if url.path in ("/", "/index.html"):
            self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif url.path == "/api/questions":
            self._json(200, json.loads(QUESTIONS.read_text(encoding="utf-8")))
        elif url.path == "/api/search":
            qs = parse_qs(url.query)
            q = (qs.get("q", [""])[0]).strip()
            if not q:
                self._json(400, {"error": "검색어가 비어 있습니다."})
                return
            try:
                k = int(qs.get("k", ["5"])[0])
            except ValueError:
                self._json(400, {"error": "k는 정수여야 합니다."})
                return
            k = max(K_MIN, min(K_MAX, k))
            self._json(200, {"query": q, "k": k, "results": vector_search(q, k)})
        elif url.path == "/api/chunks":
            got = get_collection().get(include=["documents", "metadatas"])
            items = [
                {"chunk_id": cid, "page": m["page"], "clause": m["clause"], "section": m["section"], "text": d}
                for cid, d, m in zip(got["ids"], got["documents"], got["metadatas"])
            ]
            items.sort(key=lambda x: x["chunk_id"])
            self._json(200, {"count": len(items), "chunks": items})
        else:
            self._json(404, {"error": "없는 경로입니다."})

    def log_message(self, fmt, *args) -> None:  # 접속 로그를 줄인다
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    print("모델과 DB를 불러오는 중...")
    get_model()
    get_collection()
    print(f"http://{HOST}:{PORT} 에서 실행 중 (종료: Ctrl+C)")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
