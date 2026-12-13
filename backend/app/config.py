"""Settings, read from environment variables or from backend/.env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_FOLDER = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_FOLDER / ".env", extra="ignore")

    mongodb_url: str = "mongodb://127.0.0.1:27017"
    database_name: str = "access_check"

    # The website that may call this API from another address (the Angular dev server).
    cors_origins: list[str] = ["http://localhost:4200"]

    # Off by default: when on, people can scan private addresses of this computer.
    allow_local_sites: bool = False

    page_timeout_seconds: float = 30
    # Time allowed after loading, for examining the page and taking the screenshot.
    examine_timeout_seconds: float = 20
    max_page_bytes: int = 30 * 1024 * 1024

    max_waiting_scans: int = 10
    scans_per_minute: int = 10


@lru_cache
def get_settings() -> Settings:
    return Settings()
