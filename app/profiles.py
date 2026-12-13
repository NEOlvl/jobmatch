"""Загрузка и валидация profiles.yaml."""
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, field_validator


class SearchSpec(BaseModel):
    """Одна «область поиска»: регион и (необязательно) формат работы."""

    area: str
    work_format: str | None = None


class Profile(BaseModel):
    key: str = ""
    title: str
    resume_file: str
    queries: list[str]
    employment_form: list[str] = Field(default_factory=list)
    min_salary: int = 0
    skills: dict[str, float]
    stop_words: list[str] = Field(default_factory=list)

    @field_validator("skills")
    @classmethod
    def _lower_skills(cls, v: dict[str, float]) -> dict[str, float]:
        return {k.lower(): float(w) for k, w in v.items()}


class Defaults(BaseModel):
    search: list[SearchSpec]
    period_days: int = 14


class ProfilesConfig(BaseModel):
    defaults: Defaults
    profiles: dict[str, Profile]

    def model_post_init(self, __context) -> None:
        for key, profile in self.profiles.items():
            profile.key = key


def load_profiles(path: str | Path = "profiles.yaml") -> ProfilesConfig:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return ProfilesConfig.model_validate(data)
