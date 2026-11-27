"""운영 문서 어댑터: 고객 기록, 설정 파일, 회신 문안 모델 호출을 포트 모양으로 감싼다."""

from typing import Callable


class PdbCustomers:
    def __init__(self, pdb):
        self._pdb = pdb

    def get_customer(self, uid, customer_id):
        return self._pdb.get_customer(uid, customer_id)


class SettingsFile:
    def __init__(self, load_settings: Callable[[], dict]):
        self._load = load_settings  # 호출 시점에 찾는다

    def vat_setting(self):
        return self._load()["vat_percent"]


class AnthropicDrafter:
    """회신 문안 호출. 클라이언트, 모델, 시스템 글은 호출 시점에 찾는다(테스트가 바꿔 끼울 수 있도록)."""

    def __init__(self, client: Callable, model: Callable[[], str], system: Callable[[], str]):
        self._client = client
        self._model = model
        self._system = system

    def draft(self, prompt):
        resp = self._client().messages.create(
            model=self._model(),
            max_tokens=1200,
            system=self._system(),
            messages=[{"role": "user", "content": prompt}],
        )
        return "".join(b.text for b in resp.content if b.type == "text").strip()
