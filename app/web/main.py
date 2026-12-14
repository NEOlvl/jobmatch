import asyncio
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select

from app.config import get_settings
from app.db.base import Base
from app.db.models import SearchHit, Vacancy
from app.db.session import make_engine, make_session_factory
from app.matching.scoring import score_vacancy
from app.profiles import load_profiles

app = FastAPI(title="JobMatch")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

_engine = make_engine()
_session_factory = make_session_factory(_engine)


@app.on_event("startup")
async def ensure_tables() -> None:
    # для локального sqlite/быстрого старта — create_all безопасен и в postgres (checkfirst)
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


def _best_hit(vacancy: Vacancy) -> SearchHit | None:
    return vacancy.hits[0] if vacancy.hits else None


@app.get("/", response_class=HTMLResponse)
async def dashboard(
    request: Request,
    status: str = Query("new"),
    profile: str = Query(""),
    min_score: int = Query(0),
) -> HTMLResponse:
    settings = get_settings()
    profiles = load_profiles(settings.profiles_path)

    async with _session_factory() as session:
        q = select(Vacancy).order_by(Vacancy.published_at.desc().nulls_last()).limit(500)
        if status != "all":
            q = q.where(Vacancy.status == status)
        rows = (await session.execute(q)).scalars().all()
        ids = [v.id for v in rows]
        hits = {}
        if ids:
            hit_rows = (
                await session.execute(select(SearchHit).where(SearchHit.vacancy_id.in_(ids)))
            ).scalars().all()
            for h in hit_rows:
                hits.setdefault(h.vacancy_id, h)
        counts = dict(
            (await session.execute(
                select(Vacancy.status, func.count()).group_by(Vacancy.status)
            )).all()
        )

    items = []
    for v in rows:
        hit = hits.get(v.id)
        pkey = hit.profile_key if hit else (profile or "")
        prof = profiles.profiles.get(pkey) or (
            profiles.profiles.get(profile) if profile else None
        ) or next(iter(profiles.profiles.values()), None)
        if prof is None:
            continue
        if profile and hit and hit.profile_key != profile:
            continue
        r = score_vacancy(
            name=v.name,
            key_skills=v.key_skills or [],
            description=v.description or "",
            salary_from=v.salary_from,
            salary_to=v.salary_to,
            profile_skills=prof.skills,
            stop_words=prof.stop_words,
            min_salary=prof.min_salary,
            experience=v.experience,
        )
        if r.score < min_score:
            continue
        items.append({"v": v, "hit": hit, "score": r, "profile_key": pkey})

    items.sort(key=lambda x: x["score"].score, reverse=True)

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "items": items,
            "counts": counts,
            "status": status,
            "profile": profile,
            "min_score": min_score,
            "profiles": profiles.profiles,
            "letter_threshold": settings.letter_threshold,
        },
    )


@app.post("/vacancies/{vacancy_id}/status")
async def set_status(vacancy_id: int, status: str = Form(...), back: str = Form("/")):
    if status not in {"new", "applied", "skipped", "invited", "rejected"}:
        return RedirectResponse(back, status_code=303)
    from datetime import datetime, timezone

    async with _session_factory() as session:
        v = await session.get(Vacancy, vacancy_id)
        if v:
            v.status = status
            v.status_changed_at = datetime.now(timezone.utc)
            await session.commit()
    return RedirectResponse(back, status_code=303)


async def _collect_async() -> None:
    from app.tasks.collect import run_collection

    await run_collection()


@app.post("/collect")
async def trigger_collect(background: BackgroundTasks):
    background.add_task(_collect_async)
    return RedirectResponse("/?status=all", status_code=303)
