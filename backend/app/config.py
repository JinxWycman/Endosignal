"""Settings read from backend/.env (or real environment variables)."""
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
# Absolute path, so uvicorn, seed.py and train.py share one file whatever the cwd.
SQLITE_FALLBACK = f"sqlite:///{(BACKEND_DIR / 'endosignal.db').as_posix()}"


class Settings(BaseSettings):
    DATABASE_URL: str = SQLITE_FALLBACK
    CLINICIAN_KEY: str = "demo123"
    SMS_ENABLED: bool = False
    USSD_ENABLED: bool = False
    # Optional deployed frontend URL, added to the CORS allow-list.
    FRONTEND_URL: str = ""

    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    @field_validator("DATABASE_URL")
    @classmethod
    def _normalise_database_url(cls, value: str) -> str:
        # Contract: an empty DATABASE_URL must not block anyone.
        value = value.strip()
        if not value:
            return SQLITE_FALLBACK
        # Render (and Heroku-style hosts) hand out postgres:// or postgresql://.
        # SQLAlchemy maps both to psycopg2, but only psycopg v3 is installed.
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix):]
        return value


settings = Settings()
