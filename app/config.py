from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    hh_access_token: str = ""
    hh_client_id: str = ""
    hh_client_secret: str = ""
    hh_token_cache_path: str = ".hh_token.json"
    hh_user_agent: str = "JobMatch/0.1 (change-me@example.com)"
    hh_base_url: str = "https://api.hh.ru"
    hh_request_delay_sec: float = 1.5
    hh_max_pages_per_query: int = 5

    database_url: str = "postgresql+asyncpg://jobmatch:jobmatch@localhost:5432/jobmatch"
    redis_url: str = "redis://localhost:6379/0"

    collect_hours: str = "9,14,19"
    profiles_path: str = "profiles.yaml"

    letter_threshold: int = 60
    llm_enabled: bool = False
    llm_provider: str = "anthropic"
    llm_api_key: str = ""

    @property
    def collect_hours_list(self) -> list[int]:
        return [int(h) for h in self.collect_hours.split(",") if h.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
