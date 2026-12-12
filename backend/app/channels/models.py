"""Channel-owned tables, all prefixed endo_."""

import threading
from datetime import datetime, timedelta, timezone

from sqlalchemy import JSON, Column, DateTime, Index, Integer, String, text

from app.db import Base, SessionLocal, engine, get_db

SESSION_TTL = timedelta(hours=24)


def utcnow() -> datetime:
    """Naive UTC, so SQLite and Postgres compare the same way."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class EndoPatient(Base):
    __tablename__ = "endo_patients"

    id = Column(Integer, primary_key=True)
    phone = Column(String(16), unique=True, nullable=False)
    pin_hash = Column(String(200), nullable=False)
    lang = Column(String(2), nullable=False, default="en")
    consent_at = Column(DateTime, nullable=False)
    last_ref_code = Column(String(16), nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class EndoSmsSession(Base):
    __tablename__ = "endo_sms_sessions"
    __table_args__ = (
        # At most one active session per phone, enforced by the database.
        Index(
            "uq_endo_sms_active_phone",
            "phone",
            unique=True,
            sqlite_where=text("status = 'active'"),
            postgresql_where=text("status = 'active'"),
        ),
    )

    id = Column(Integer, primary_key=True)
    phone = Column(String(16), index=True, nullable=False)
    status = Column(String(12), nullable=False, default="active")
    current_step = Column(Integer, nullable=False, default=0)
    # {"answers": {...}, "red_flags": {...}} plus "ref_code" and "level" when completed.
    # SQLAlchemy does not see in-place edits of JSON: always assign a new dict.
    data = Column(JSON, nullable=False, default=dict)
    invalid_count = Column(Integer, nullable=False, default=0)
    last_message_id = Column(String(64), nullable=True)
    ussd_session_id = Column(String(128), unique=True, nullable=True)
    expires_at = Column(DateTime, nullable=False, default=lambda: utcnow() + SESSION_TTL)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class EndoPinAttempt(Base):
    """Wrong-PIN counter per phone, so the lockout survives restarts."""
    __tablename__ = "endo_pin_attempts"

    id = Column(Integer, primary_key=True)
    phone = Column(String(16), unique=True, nullable=False)
    failed_count = Column(Integer, nullable=False, default=0)
    locked_until = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


_tables_ready = False
_tables_lock = threading.Lock()


def init_channel_tables() -> None:
    """Create the channel tables once. Called on first use, so main.py needs no change."""
    global _tables_ready
    if _tables_ready:
        return
    with _tables_lock:
        if not _tables_ready:
            Base.metadata.create_all(
                bind=engine, tables=[EndoPatient.__table__, EndoSmsSession.__table__,
                        EndoPinAttempt.__table__]
            )
            _tables_ready = True
