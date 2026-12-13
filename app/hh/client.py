"""Клиент публичного API hh.ru (только чтение вакансий).

Бережное отношение к API: пауза между запросами, ETag-кэш, остановка при
капче/403/429 (без повторов — это сигнал «притормозить», а не «ретраить»).
"""
import asyncio
import logging
from collections.abc import Awaitable, Callable

import httpx

logger = logging.getLogger(__name__)


class HHError(Exception):
    pass


class HHAuthError(HHError):
    """403 / captcha_required / 401: нет или не принят токен приложения."""


class HHRateLimited(HHError):
    """429: слишком частые запросы."""


class HHClient:
    def __init__(
        self,
        *,
        base_url: str = "https://api.hh.ru",
        access_token: str = "",
        user_agent: str,
        delay_sec: float = 1.5,
        max_retries: int = 2,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        headers = {"User-Agent": user_agent, "HH-User-Agent": user_agent}
        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"
        self._http = httpx.AsyncClient(
            base_url=base_url, headers=headers, timeout=30, transport=transport
        )
        self._delay = delay_sec
        self._max_retries = max_retries
        self._sleep = sleep
        self._etags: dict[str, tuple[str, dict]] = {}
        self._first = True
        self.requests_made = 0

    async def __aenter__(self) -> "HHClient":
        return self

    async def __aexit__(self, *exc) -> None:
        await self._http.aclose()

    async def _get(self, path: str, params: dict | None = None) -> dict:
        key = httpx.URL(path, params=params).__str__() if params else path
        for attempt in range(self._max_retries + 1):
            if not self._first:
                await self._sleep(self._delay)
            self._first = False

            headers = {}
            if key in self._etags:
                headers["If-None-Match"] = self._etags[key][0]
            self.requests_made += 1
            resp = await self._http.get(path, params=params, headers=headers)

            if resp.status_code == 304 and key in self._etags:
                return self._etags[key][1]
            if resp.status_code in (401, 403):
                raise HHAuthError(f"{resp.status_code} на {path}: {resp.text[:200]}")
            if resp.status_code == 429:
                raise HHRateLimited(f"429 на {path}")
            if resp.status_code >= 500:
                if attempt < self._max_retries:
                    logger.warning("hh %s -> %s, повтор %s", path, resp.status_code, attempt + 1)
                    await self._sleep(self._delay * 2 ** (attempt + 1))
                    continue
                raise HHError(f"{resp.status_code} на {path}")
            if resp.status_code >= 400:
                raise HHError(f"{resp.status_code} на {path}: {resp.text[:200]}")

            data = resp.json()
            if etag := resp.headers.get("ETag"):
                self._etags[key] = (etag, data)
            return data
        raise HHError(f"не удалось получить {path}")  # pragma: no cover

    async def search_vacancies(self, params: dict) -> dict:
        return await self._get("/vacancies", params)

    async def get_vacancy(self, hh_id: str) -> dict:
        return await self._get(f"/vacancies/{hh_id}")
