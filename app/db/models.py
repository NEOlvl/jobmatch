from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Vacancy(Base):
    __tablename__ = "vacancies"

    id: Mapped[int] = mapped_column(primary_key=True)
    hh_id: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(512))
    employer_name: Mapped[str | None] = mapped_column(String(512))
    area_name: Mapped[str | None] = mapped_column(String(255))
    salary_from: Mapped[int | None] = mapped_column(Integer)
    salary_to: Mapped[int | None] = mapped_column(Integer)
    salary_currency: Mapped[str | None] = mapped_column(String(8))
    salary_gross: Mapped[bool | None]
    experience: Mapped[str | None] = mapped_column(String(32))
    employment_form: Mapped[str | None] = mapped_column(String(32))
    work_formats: Mapped[list] = mapped_column(JSON, default=list)
    key_skills: Mapped[list] = mapped_column(JSON, default=list)
    description: Mapped[str] = mapped_column(Text, default="")
    url: Mapped[str] = mapped_column(String(512))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # статус ставится вручную: new | applied | skipped | invited | rejected
    status: Mapped[str] = mapped_column(String(16), default="new", index=True)
    applied_profile: Mapped[str | None] = mapped_column(String(64))
    status_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    hits: Mapped[list["SearchHit"]] = relationship(back_populates="vacancy")


class SearchHit(Base):
    """Какой профиль нашёл вакансию (по какому запросу). Пара уникальна."""

    __tablename__ = "search_hits"
    __table_args__ = (UniqueConstraint("vacancy_id", "profile_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    vacancy_id: Mapped[int] = mapped_column(ForeignKey("vacancies.id", ondelete="CASCADE"))
    profile_key: Mapped[str] = mapped_column(String(64), index=True)
    query: Mapped[str] = mapped_column(String(255))
    found_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    vacancy: Mapped[Vacancy] = relationship(back_populates="hits")


class FetchRun(Base):
    __tablename__ = "fetch_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    requests_made: Mapped[int] = mapped_column(Integer, default=0)
    new_vacancies: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)
