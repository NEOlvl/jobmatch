import asyncio

from celery import Celery
from celery.schedules import crontab

from app.config import get_settings

settings = get_settings()

celery_app = Celery("jobmatch", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.timezone = "Europe/Samara"
celery_app.conf.beat_schedule = {
    "collect-vacancies": {
        "task": "jobmatch.collect",
        "schedule": crontab(minute=0, hour=",".join(map(str, settings.collect_hours_list))),
    }
}


@celery_app.task(name="jobmatch.collect")
def collect_task() -> dict:
    from app.tasks.collect import run_collection

    return asyncio.run(run_collection())
