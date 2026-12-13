"""Сбор вакансий: поиск по запросам профилей, дедупликация, догрузка деталей новых."""
import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import FetchRun, SearchHit, Vacancy
from app.hh.client import HHClient, HHError
from app.hh.parsing import parse_vacancy
from app.profiles import Profile, ProfilesConfig

logger = logging.getLogger(__name__)

INCREMENTAL_PERIOD_DAYS = 3


def build_search_params(
    profile: Profile, query: str, area: str, work_format: str | None, period: int, page: int
) -> dict:
    params: dict = {
        "text": query,
        "area": area,
        "period": period,
        "order_by": "publication_time",
        "per_page": 100,
        "page": page,
    }
    if work_format:
        params["work_format"] = work_format
    if profile.employment_form:
        params["employment_form"] = profile.employment_form
    return params


class Collector:
    def __init__(
        self,
        client: HHClient,
        sessions: async_sessionmaker[AsyncSession],
        config: ProfilesConfig,
        max_pages: int = 5,
    ) -> None:
        self.client = client
        self.sessions = sessions
        self.config = config
        self.max_pages = max_pages

    async def run(self) -> FetchRun:
        async with self.sessions() as db:
            has_success = await db.scalar(
                select(FetchRun.id).where(FetchRun.error.is_(None), FetchRun.finished_at.is_not(None)).limit(1)
            )
            run = FetchRun()
            db.add(run)
            await db.commit()

            period = INCREMENTAL_PERIOD_DAYS if has_success else self.config.defaults.period_days
            try:
                await self._collect(db, run, period)
            except HHError as exc:  # капча/403/429/5xx — останавливаемся, не долбим API
                logger.error("Сбор остановлен: %s", exc)
                run.error = str(exc)
            run.requests_made = self.client.requests_made
            run.finished_at = datetime.now(timezone.utc)
            await db.commit()
            return run

    async def _collect(self, db: AsyncSession, run: FetchRun, period: int) -> None:
        for profile in self.config.profiles.values():
            for query in profile.queries:
                for spec in self.config.defaults.search:
                    await self._collect_query(db, run, profile, query, spec.area, spec.work_format, period)

    async def _collect_query(self, db, run, profile, query, area, work_format, period) -> None:
        for page in range(self.max_pages):
            params = build_search_params(profile, query, area, work_format, period, page)
            data = await self.client.search_vacancies(params)
            items = data.get("items", [])
            for item in items:
                await self._store(db, run, profile, query, item)
            await db.commit()
            if page + 1 >= data.get("pages", 1) or not items:
                break

    async def _store(self, db: AsyncSession, run: FetchRun, profile: Profile, query: str, item: dict) -> None:
        hh_id = str(item["id"])
        vacancy = await db.scalar(select(Vacancy).where(Vacancy.hh_id == hh_id))
        if vacancy is None:
            # новая вакансия: один запрос за полным описанием и навыками
            detail = await self.client.get_vacancy(hh_id)
            vacancy = Vacancy(**parse_vacancy(detail))
            db.add(vacancy)
            await db.flush()
            run.new_vacancies += 1
        hit = await db.scalar(
            select(SearchHit.id).where(SearchHit.vacancy_id == vacancy.id, SearchHit.profile_key == profile.key)
        )
        if hit is None:
            db.add(SearchHit(vacancy_id=vacancy.id, profile_key=profile.key, query=query))
            await db.flush()
