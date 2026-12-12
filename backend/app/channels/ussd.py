"""USSD callback. Mounted by the backend at /api/channels/ussd.

Africa's Talking sends the whole input so far in "text", joined with "*", so each
request is handled from the start of that path. Never log "text": it holds PINs.
"""

import logging
import os
import re
import threading
from collections import OrderedDict

from fastapi import APIRouter, BackgroundTasks, Depends
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from . import at_client, models
from .conversation import (
    active_session, find_patient, last_result, phone_lock, send_first_question, start_session,
)
from .models import EndoPatient, EndoSmsSession, utcnow
from app.services.privacy import forget_patient

from .lockout import check_pin, is_locked
from .security import hash_pin, read_fields, require_webhook_secret
from .ussd_menu import CHOOSE_LANGUAGE, LANGUAGES, screen

logger = logging.getLogger("endosignal.channels")
router = APIRouter()

# Replay protection: (sessionId, phone, text) -> response already given.
_replies: "OrderedDict[tuple[str, str, str], str]" = OrderedDict()
_replies_lock = threading.Lock()


def reset_memory() -> None:
    _replies.clear()


@router.post("", response_class=PlainTextResponse, dependencies=[Depends(require_webhook_secret)])
def ussd_callback(
    background: BackgroundTasks,
    fields: dict = Depends(read_fields),
    db: Session = Depends(models.get_db),
) -> str:
    expected_code = os.getenv("USSD_SERVICE_CODE")
    if expected_code and fields.get("serviceCode") != expected_code:
        return screen("en", "invalid")
    phone = at_client.normalise_phone(fields.get("phoneNumber"))
    if not phone:
        return screen("en", "unsupported")

    session_id = fields.get("sessionId", "")[:128]
    text = fields.get("text", "").strip()
    key = (session_id, phone, text)
    try:
        models.init_channel_tables()
        with phone_lock(phone):
            if session_id and key in _replies:
                return _replies[key]
            reply = _handle(db, phone, session_id, text, background)
            if session_id:
                with _replies_lock:
                    _replies[key] = reply
                    while len(_replies) > 1000:
                        _replies.popitem(last=False)
            return reply
    except Exception as exc:  # exception text can contain the phone: log the type only
        db.rollback()
        logger.error("USSD failed for %s: %s", at_client.mask_phone(phone), type(exc).__name__)
        return screen("en", "unavailable")


def _handled_before(db: Session, session_id: str) -> bool:
    """True if this USSD session already created an SMS session (survives restarts)."""
    if not session_id:
        return False
    return (
        db.query(EndoSmsSession.id)
        .filter(EndoSmsSession.ussd_session_id == session_id)
        .first()
    ) is not None


def _handle(
    db: Session, phone: str, session_id: str, text: str, background: BackgroundTasks
) -> str:
    patient = find_patient(db, phone)
    lang = patient.lang if patient else "en"
    parts = text.split("*") if text else []

    if not parts:
        return screen(lang, "welcome")
    if parts[0] == "1":
        return _register(db, phone, patient, session_id, parts, background)
    if parts[0] == "2":
        return _login(db, patient, session_id, parts, background)
    if parts == ["3"]:
        return screen(lang, "about")
    return screen(lang, "invalid")


def _register(
    db: Session, phone: str, patient: EndoPatient | None, session_id: str,
    parts: list[str], background: BackgroundTasks,
) -> str:
    """1 * language * PIN * confirm PIN * consent"""
    if patient:
        if len(parts) == 5 and _handled_before(db, session_id):
            return screen(patient.lang, "registered")
        return screen(patient.lang, "already_registered")
    if len(parts) == 1:
        return CHOOSE_LANGUAGE
    lang = LANGUAGES.get(parts[1])
    if not lang or len(parts) > 5:
        return screen(lang or "en", "invalid")
    if len(parts) == 2:
        return screen(lang, "create_pin")
    pin = parts[2]
    if not re.fullmatch(r"[0-9]{4}", pin):
        return screen(lang, "bad_pin")
    if len(parts) == 3:
        return screen(lang, "confirm_pin")
    if parts[3] != pin:
        return screen(lang, "pin_mismatch")
    if len(parts) == 4:
        return screen(lang, "consent")
    if parts[4] == "2":
        return screen(lang, "goodbye")
    if parts[4] != "1":
        return screen(lang, "invalid")

    db.add(EndoPatient(phone=phone, pin_hash=hash_pin(pin), lang=lang, consent_at=utcnow()))
    # An old session can only exist if the patient row was removed by hand.
    if not active_session(db, phone):
        start_session(db, phone, session_id)
    db.commit()
    background.add_task(send_first_question, phone, lang)
    return screen(lang, "registered")


def _login(
    db: Session, patient: EndoPatient | None, session_id: str,
    parts: list[str], background: BackgroundTasks,
) -> str:
    """2 * PIN * menu choice [* confirm]"""
    if not patient:
        return screen("en", "not_registered")
    lang = patient.lang
    if len(parts) == 1:
        return screen(lang, "locked" if is_locked(db, patient.phone) else "enter_pin")
    outcome = check_pin(db, patient, parts[1])
    if outcome != "ok":
        return screen(lang, "locked" if outcome == "locked" else "wrong_pin")
    if len(parts) == 2:
        return screen(lang, "menu")

    choice = parts[2]
    if choice == "3":  # 2 * PIN * 3 * (1 delete | 2 cancel)
        if len(parts) == 3:
            return screen(lang, "delete_confirm")
        if len(parts) == 4 and parts[3] == "1":
            phone = patient.phone  # the row is gone after forget_patient
            forget_patient(db, phone)
            logger.info("Patient data deleted for %s", at_client.mask_phone(phone))
            return screen(lang, "deleted")
        if len(parts) == 4 and parts[3] == "2":
            return screen(lang, "goodbye")
        return screen(lang, "invalid")
    if len(parts) > 3:
        return screen(lang, "invalid")

    if choice == "1":
        if _handled_before(db, session_id):
            return screen(lang, "started")
        if active_session(db, patient.phone):
            return screen(lang, "in_progress")
        start_session(db, patient.phone, session_id)
        db.commit()
        background.add_task(send_first_question, patient.phone, lang)
        return screen(lang, "started")
    if choice == "2":
        result = last_result(db, patient)
        if not result:
            return screen(lang, "no_results")
        return screen(lang, "last_result", level=result[0], ref=result[1])
    if choice == "0":
        return screen(lang, "goodbye")
    return screen(lang, "invalid")
