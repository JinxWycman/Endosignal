"""Settings read from backend/.env (or real environment variables)."""
from pathlib import Path

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
# Absolute path, so uvicorn, seed.py and train.py share one file whatever the cwd.
SQLITE_FALLBACK = f"sqlite:///{(BACKEND_DIR / 'endosignal.db').as_posix()}"


class Settings(BaseSettings):
    DATABASE_URL: str = SQLITE_FALLBACK
    # The shared demo key. Accepted only when DEMO_MODE is true; real clinicians
    # get personal keys from create_clinician.py.
    CLINICIAN_KEY: str = "demo123"
    DEMO_MODE: bool = False
    # How many proxies in front of the app append to X-Forwarded-For (Render: 1).
    # 0 = use the socket address. Used to find the client IP for rate limits.
    TRUSTED_PROXY_HOPS: int = 0
    # Risk levels: low < RISK_LOW_MAX <= moderate < RISK_HIGH_MIN <= high.
    # Do not change these defaults without the Phase 5 evaluation evidence.
    RISK_LOW_MAX: float = 0.35
    RISK_HIGH_MIN: float = 0.60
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


    @model_validator(mode="after")
    def _check_thresholds(self) -> "Settings":
        if not 0 < self.RISK_LOW_MAX < self.RISK_HIGH_MIN < 1:
            raise ValueError("Need 0 < RISK_LOW_MAX < RISK_HIGH_MIN < 1")
        return self


settings = Settings()
