from app.collector.service import Collector
from app.config import get_settings
from app.db.session import make_engine, make_session_factory
from app.hh.client import HHClient
from app.profiles import load_profiles


async def run_collection() -> dict:
    from app.hh.auth import AppTokenManager

    settings = get_settings()
    token = settings.hh_access_token
    if not token:
        if not (settings.hh_client_id and settings.hh_client_secret):
            return {"error": "нет ни HH_ACCESS_TOKEN, ни HH_CLIENT_ID/HH_CLIENT_SECRET"}
        token = AppTokenManager(
            settings.hh_client_id, settings.hh_client_secret, settings.hh_token_cache_path
        ).get_token()
    engine = make_engine(null_pool=True)
    try:
        async with HHClient(
            base_url=settings.hh_base_url,
            access_token=token,
            user_agent=settings.hh_user_agent,
            delay_sec=settings.hh_request_delay_sec,
        ) as client:
            collector = Collector(
                client,
                make_session_factory(engine),
                load_profiles(settings.profiles_path),
                max_pages=settings.hh_max_pages_per_query,
            )
            run = await collector.run()
        return {"requests": run.requests_made, "new": run.new_vacancies, "error": run.error}
    finally:
        await engine.dispose()
