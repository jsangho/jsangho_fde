"""평가표 유스케이스: 평가 보고서 조각(HTML)을 돌려준다. 보고서가 없으면 오류를 올린다."""


class EvaluationPageError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


class EvaluationPageService:
    def __init__(self, store):
        self._store = store

    def fragment(self) -> str:
        if not self._store.body_exists():
            raise EvaluationPageError(404, "평가 보고서가 아직 없습니다. build_report.py를 먼저 실행하세요.")
        return self._store.read_body()
