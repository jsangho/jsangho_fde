"""요청 기록 파일(JSON Lines) 어댑터. 경로는 호출 시점에 찾는다."""

import json
from typing import Callable


class JsonlRequestLog:
    def __init__(self, path: Callable):
        self._path = path

    def write(self, row):
        """요청 1건을 한 줄로 남긴다. 원문 API 키는 기록하지 않는다."""
        with self._path().open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
