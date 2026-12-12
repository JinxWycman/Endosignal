from datetime import datetime, timezone
from sqlalchemy import JSON, Boolean, Column, DateTime, Float, ForeignKey, Integer, String
from app.db import Base


class Assessment(Base):
    __tablename__ = "assessments"

    id = Column(Integer, primary_key=True, index=True)
    ref_code = Column(String, unique=True, index=True, nullable=False)
    channel = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    answers = Column(JSON, nullable=False)
    red_flags = Column(JSON, nullable=False)
    urgent = Column(Boolean, nullable=False)
    urgent_reasons = Column(JSON, nullable=False)
    level = Column(String, nullable=False)
    probability = Column(Float, nullable=True)
    top_factors = Column(JSON, nullable=False)
    advice = Column(String, nullable=False)
    clinician_suggestions = Column(JSON, nullable=False)
    status = Column(String, default="new", nullable=False)
    phone = Column(String, nullable=True)  # never returned by API


class Clinician(Base):
    """One account per clinician. The personal key is "<key_id>.<secret>": key_id finds
    the row, and only a PBKDF2 hash of the secret is stored (see create_clinician.py)."""
    __tablename__ = "clinicians"

    id = Column(Integer, primary_key=True)
    name = Column(String(120), nullable=False)
    facility = Column(String(200), nullable=True)
    key_id = Column(String(16), unique=True, index=True, nullable=False)
    key_hash = Column(String(200), nullable=False)
    active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class AuditEvent(Base):
    """Who did what to which case. Never answers or phone numbers.
    clinician_id is null when the shared demo key (DEMO_MODE) was used."""
    __tablename__ = "audit_events"

    id = Column(Integer, primary_key=True)
    clinician_id = Column(Integer, ForeignKey("clinicians.id"), nullable=True, index=True)
    action = Column(String(32), nullable=False)
    ref_code = Column(String(16), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
