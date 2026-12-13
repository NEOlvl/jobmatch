import json
import time

import httpx
import pytest

from app.hh.auth import AppTokenManager, HHTokenError


def make_transport(handler):
    return httpx.MockTransport(handler)


def test_fetches_and_caches_token(tmp_path):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json={"access_token": "tok123"})

    tm = AppTokenManager("id", "secret", tmp_path / "c.json", transport=make_transport(handler))
    assert tm.get_token() == "tok123"
    assert tm.get_token() == "tok123"
    assert len(calls) == 1  # второй раз — из кэша


def test_refreshes_expired_token(tmp_path):
    cache = tmp_path / "c.json"
    cache.write_text(json.dumps({"access_token": "old", "expires_at": time.time() - 10}))

    def handler(request):
        return httpx.Response(200, json={"access_token": "new"})

    tm = AppTokenManager("id", "secret", cache, transport=make_transport(handler))
    assert tm.get_token() == "new"


def test_invalidate_forces_refetch(tmp_path):
    tm = AppTokenManager(
        "id", "secret", tmp_path / "c.json",
        transport=make_transport(lambda r: httpx.Response(200, json={"access_token": "t"})),
    )
    tm.get_token()
    tm.invalidate()
    assert not (tmp_path / "c.json").exists()


def test_refresh_too_early_raises_clear_error(tmp_path):
    def handler(request):
        return httpx.Response(403, json={"error": "forbidden", "error_description": "app token refresh too early"})

    tm = AppTokenManager("id", "secret", tmp_path / "c.json", transport=make_transport(handler))
    with pytest.raises(HHTokenError, match="refresh too early"):
        tm.get_token()
