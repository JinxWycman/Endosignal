"""USSD PIN checks with a lockout: 5 wrong PINs lock the phone for 30 minutes.

Stored in endo_pin_attempts, so a restart does not reset it. Never log PINs.
"""
from datetime import timedelta
from typing import Literal

from sqlalchemy.orm import Session

from .models import EndoPatient, EndoPinAttempt, utcnow
from .security import verify_pin

MAX_ATTEMPTS = 5
LOCK_TIME = timedelta(minutes=30)

PinResult = Literal["ok", "wrong", "locked"]


def _row(db: Session, phone: str) -> EndoPinAttempt | None:
    return db.query(EndoPinAttempt).filter(EndoPinAttempt.phone == phone).first()


def is_locked(db: Session, phone: str) -> bool:
    row = _row(db, phone)
    return bool(row and row.locked_until and row.locked_until > utcnow())


def check_pin(db: Session, patient: EndoPatient, pin: str) -> PinResult:
    """Verify a PIN, counting failures. A locked phone is refused without checking."""
    if is_locked(db, patient.phone):
        return "locked"
    row = _row(db, patient.phone)
    if verify_pin(pin, patient.pin_hash):
        if row and row.failed_count:
            row.failed_count = 0
            db.commit()
        return "ok"
    if row is None:
        row = EndoPinAttempt(phone=patient.phone, failed_count=0)
        db.add(row)
    row.failed_count += 1
    locked = row.failed_count >= MAX_ATTEMPTS
    if locked:
        row.locked_until = utcnow() + LOCK_TIME
        row.failed_count = 0
    db.commit()
    return "locked" if locked else "wrong"
