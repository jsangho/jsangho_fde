"""평가 보고서 파일 어댑터: 보고서 조각 HTML을 읽는다. 경로는 호출 시점에 찾는다."""


class EvaluationFiles:
    def __init__(self, body_path):
        self._body = body_path

    def body_exists(self):
        return self._body().exists()

    def read_body(self):
        return self._body().read_text(encoding="utf-8")
