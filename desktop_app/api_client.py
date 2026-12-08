"""Клиент Django REST API для Desktop-приложения."""
import json
from typing import Any, Dict, Optional

try:
    import requests
except ImportError:  # прямое подключение к core_engine без requests
    requests = None

DEFAULT_BASE_URL = "http://127.0.0.1:8000"


class ApiError(Exception):
    """Ошибка ответа API."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(f"HTTP {status_code}: {message}")
        self.status_code = status_code
        self.message = message


class ApiClient:
    """HTTP-клиент к REST API Django. При недоступности сервера
    приложение переключается на локальное ядро core_engine."""

    def __init__(self, base_url: str = DEFAULT_BASE_URL, timeout: float = 300.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _request(self, method: str, path: str, payload: Optional[Dict] = None) -> Any:
        if requests is None:
            raise ApiError(0, "Библиотека requests не установлена")
        url = f"{self.base_url}{path}"
        resp = requests.request(method, url, json=payload, timeout=self.timeout)
        if resp.status_code >= 400:
            try:
                detail = resp.json()
                message = detail.get("error") or json.dumps(detail, ensure_ascii=False)
            except ValueError:
                message = resp.text[:200]
            raise ApiError(resp.status_code, message)
        if resp.status_code == 204 or not resp.content:
            return None
        return resp.json()

    # Документы
    def list_documents(self) -> Any:
        return self._request("GET", "/api/documents/")

    def upload_document(self, title: str, content: str, k: int = 3) -> Any:
        return self._request("POST", "/api/documents/",
                             {"title": title, "content": content, "k": k})

    def delete_document(self, doc_id: int) -> None:
        self._request("DELETE", f"/api/documents/{doc_id}/")

    # Сравнение
    def compare(self, payload: Dict) -> Any:
        return self._request("POST", "/api/compare/", payload)

    # Поиск и эксперименты
    def search(self, payload: Dict) -> Any:
        return self._request("POST", "/api/search/", payload)

    def benchmark(self, payload: Dict) -> Any:
        return self._request("POST", "/api/benchmark/", payload)

    # Журнал действий
    def list_logs(self) -> Any:
        return self._request("GET", "/api/logs/")

    def clear_logs(self) -> None:
        self._request("DELETE", "/api/logs/")
