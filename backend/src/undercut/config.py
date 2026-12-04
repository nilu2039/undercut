from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

API_ROOT = Path(__file__).resolve().parents[2]  # .../undercut/api
REPO_ROOT = API_ROOT.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(REPO_ROOT / ".env", API_ROOT / ".env"), extra="ignore")

    database_url: str = "postgresql+psycopg://undercut:undercut@localhost:5432/undercut"
    redis_url: str = "redis://localhost:6379/0"

    openai_api_key: str | None = None  # embeddings, extraction, answers
    # the model that writes answers; the scope step and the eval graders stay on answer.MODEL (mini)
    answer_model: str = "gpt-5.4"  # beat mini on cited docs (0.98 vs 0.90) and consistency answers, Dec 4
    answer_reasoning_effort: str | None = None  # e.g. "low" / "medium"; None = the model's default
    grader_model: str = "gpt-5.4-mini"  # eval-answers' point grader and claims checker

    # API (undercut.server): /ask answers are cached and rate-limited per client IP in Redis.
    ask_cache_ttl_seconds: int = 24 * 3600
    # token bucket per IP: up to ask_burst new questions at once, refilled at ask_limit_per_hour
    ask_burst: int = 5
    ask_limit_per_hour: int = 30
    # all clients together: model spend on new /ask answers per UTC day (about 2 cents a question on gpt-5.4)
    ask_daily_spend_cap_usd: float = 2.0
    # browser origins allowed to call the API (the web/ app); JSON list in .env, e.g. ["https://example.org"]
    cors_origins: list[str] = ["http://localhost:3000"]

    data_dir: Path = API_ROOT / "data"

    scraper_user_agent: str = "undercut/0.1 (non-commercial research project)"
    scraper_delay_seconds: float = 1.0
    fia_base_url: str = "https://www.fia.com"

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def interim_dir(self) -> Path:
        return self.data_dir / "interim"

    @property
    def decisions_dir(self) -> Path:
        return self.raw_dir / "decisions"


@lru_cache
def get_settings() -> Settings:
    return Settings()
