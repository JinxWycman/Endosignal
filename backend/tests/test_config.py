"""Unit tests for settings parsing (no app, no database)."""
import pytest

from app.config import SQLITE_FALLBACK, Settings


@pytest.mark.parametrize("given, expected", [
    ("postgres://u:p@host:5432/db", "postgresql+psycopg://u:p@host:5432/db"),
    ("postgresql://u:p@host/db?sslmode=require", "postgresql+psycopg://u:p@host/db?sslmode=require"),
    ("  postgres://u:p@host/db  ", "postgresql+psycopg://u:p@host/db"),
    # Already explicit: left alone.
    ("postgresql+psycopg://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
    ("sqlite:///./x.db", "sqlite:///./x.db"),
    # Empty falls back to the local SQLite file.
    ("", SQLITE_FALLBACK),
    ("   ", SQLITE_FALLBACK),
])
def test_database_url_normalised(given, expected):
    assert Settings(_env_file=None, DATABASE_URL=given).DATABASE_URL == expected
