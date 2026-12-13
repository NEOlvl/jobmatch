"""Токен приложения hh.ru по client_credentials с файловым кэшем.

hh не даёт перевыпускать app-token «слишком рано» («app token refresh too early»),
поэтому токен живёт в кэше до истечения; обновляем только по expiry или по 401.
"""
import json
import logging
import time
from pathlib import Path

import httpx

logger = logging.getLogger(__name__)

TOKEN_URL = "https://hh.ru/oauth/token"
# app-токены hh живут ~2 недели; перестраховываемся сутками
SAFETY_MARGIN_SEC = 86400


class HHTokenError(Exception):
    pass


class AppTokenManager:
    def __init__(
        self,
        client_id: str,
        client_secret: str,
        cache_path: str | Path = ".hh_token.json",
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.cache_path = Path(cache_path)
        self._transport = transport

    def _read_cache(self) -> dict | None:
        try:
            data = json.loads(self.cache_path.read_text(encoding="utf-8"))
            if data.get("access_token") and data.get("expires_at"):
                return data
        except (OSError, ValueError):
            pass
        return None

    def _write_cache(self, token: str, expires_in: int) -> None:
        payload = {
            "access_token": token,
            "expires_at": time.time() + expires_in - SAFETY_MARGIN_SEC,
        }
        self.cache_path.write_text(json.dumps(payload), encoding="utf-8")

    def _request_token(self) -> str:
        with httpx.Client(transport=self._transport, timeout=30) as http:
            resp = http.post(
                TOKEN_URL,
                data={
                    "grant_type": "client_credentials",
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                },
            )
        if resp.status_code != 200:
            raise HHTokenError(f"token endpoint {resp.status_code}: {resp.text[:200]}")
        data = resp.json()
        token = data.get("access_token")
        if not token:
            raise HHTokenError(f"нет access_token в ответе: {str(data)[:200]}")
        # hh не возвращает expires_in для app-токенов — считаем консервативно 13 дней
        self._write_cache(token, int(data.get("expires_in", 13 * 86400)))
        logger.info("app-token hh получен и закэширован")
        return token

    def get_token(self) -> str:
        cached = self._read_cache()
        if cached and cached["expires_at"] > time.time():
            return cached["access_token"]
        return self._request_token()

    def invalidate(self) -> None:
        """По 401: кэш протух — удалить, следующий get_token запросит новый."""
        try:
            self.cache_path.unlink()
        except OSError:
            pass
