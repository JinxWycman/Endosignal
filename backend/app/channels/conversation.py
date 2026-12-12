"""The two-way SMS questionnaire."""

import logging
import threading
import time
from collections import OrderedDict, defaultdict
from typing import Any, Optional

from sqlalchemy.orm import Session

from . import at_client, models
from .flows import (
    LEVEL_NAMES, NEXT_STEP, RED_FLAG_KEYS, SYMPTOM_FLOW, INVALID_HINT,
    first_message, format_question, parse_reply, sms_text,
)
from app.services.assessment import run_assessment

from .models import EndoPatient, EndoSmsSession, utcnow

logger = logging.getLogger("endosignal.channels")

MAX_INVALID = 3
NOT_REGISTERED_COOLDOWN = 5 * 60  # seconds

# In-memory state: fine for a single backend process.
_phone_locks: dict[str, threading.Lock] = defaultdict(threading.Lock)
_not_registered_sent: dict[str, float] = {}
_processed_ids: "OrderedDict[str, None]" = OrderedDict()


def phone_lock(phone: str) -> threading.Lock:
    """Serialises work for one phone so two quick messages cannot race."""
    return _phone_locks[phone]


def reset_memory() -> None:
    _not_registered_sent.clear()
    _processed_ids.clear()


def get_field(result: Any, name: str, default: Any = None) -> Any:
    """run_assessment returns an object; the stub returns a dict."""
    if isinstance(result, dict):
        return result.get(name, default)
    return getattr(result, name, default)


def find_patient(db: Session, phone: str) -> Optional[EndoPatient]:
    return db.query(EndoPatient).filter(EndoPatient.phone == phone).first()


def active_session(db: Session, phone: str) -> Optional[EndoSmsSession]:
    """Return the live session for a phone, expiring it first if it is too old."""
    session = (
        db.query(EndoSmsSession)
        .filter(EndoSmsSession.phone == phone, EndoSmsSession.status == "active")
        .first()
    )
    if session and session.expires_at < utcnow():
        session.status = "expired"
        db.commit()
        return None
    return session


def start_session(db: Session, phone: str, ussd_session_id: Optional[str] = None) -> None:
    """Create a session at step 0. The caller commits and sends the first question."""
    db.add(EndoSmsSession(
        phone=phone,
        data={"answers": {}, "red_flags": {}},
        ussd_session_id=ussd_session_id or None,
    ))


def send_first_question(phone: str, lang: str) -> None:
    at_client.send_sms(phone, first_message(lang))


def last_result(db: Session, patient: EndoPatient) -> Optional[tuple[str, str]]:
    """(localised level, ref code) of the patient's last completed check, or None."""
    if not patient.last_ref_code:
        return None
    sessions = (
        db.query(EndoSmsSession)
        .filter(EndoSmsSession.phone == patient.phone, EndoSmsSession.status == "completed")
        .order_by(EndoSmsSession.id.desc())
    )
    for session in sessions:
        if session.data.get("ref_code") == patient.last_ref_code:
            level = session.data.get("level", "")
            names = LEVEL_NAMES.get(patient.lang, LEVEL_NAMES["en"])
            return names.get(level, level), patient.last_ref_code
    return None


class SMSConversation:
    """Routes one inbound SMS."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def handle(self, phone: str, text: str, message_id: Optional[str] = None) -> None:
        text = (text or "").strip()
        number = at_client.normalise_phone(phone)
        if not text:
            return
        if not number:
            logger.warning("Ignored SMS from unsupported number %s", at_client.mask_phone(phone))
            return
        with phone_lock(number):
            if self._seen(number, message_id):
                return
            self._route(number, text, message_id)

    def _seen(self, phone: str, message_id: Optional[str]) -> bool:
        """Africa's Talking may deliver a message twice: process each id once."""
        if not message_id:
            return False
        if message_id in _processed_ids:
            return True
        stored = (
            self.db.query(EndoSmsSession.id)
            .filter(EndoSmsSession.phone == phone,
                    EndoSmsSession.last_message_id == message_id)
            .first()
        )
        _processed_ids[message_id] = None
        while len(_processed_ids) > 2000:
            _processed_ids.popitem(last=False)
        return stored is not None

    def _route(self, phone: str, text: str, message_id: Optional[str]) -> None:
        patient = find_patient(self.db, phone)
        if not patient:
            now = time.monotonic()
            last = _not_registered_sent.get(phone)
            if last is None or now - last >= NOT_REGISTERED_COOLDOWN:
                _not_registered_sent[phone] = now
                at_client.send_sms(phone, sms_text("en", "not_registered", code=at_client.ussd_code()))
            return

        command = text.upper().rstrip(".!")
        if command == "STOP":
            self._stop(patient)
        elif command == "HELP":
            self._reply(patient, "help")
        elif command in ("STATUS", "RESULT"):
            self._status(patient)
        elif command == "START":
            self._start(patient)
        else:
            self._answer(patient, text, message_id)

    def _reply(self, patient: EndoPatient, key: str, **values: str) -> None:
        at_client.send_sms(patient.phone, sms_text(patient.lang, key, **values))

    def _stop(self, patient: EndoPatient) -> None:
        session = active_session(self.db, patient.phone)
        if not session:
            self._reply(patient, "no_session", code=at_client.ussd_code())
            return
        session.status = "cancelled"
        self.db.commit()
        self._reply(patient, "cancelled", code=at_client.ussd_code())

    def _status(self, patient: EndoPatient) -> None:
        result = last_result(self.db, patient)
        if result:
            self._reply(patient, "status", level=result[0], ref=result[1])
        else:
            self._reply(patient, "no_results")

    def _start(self, patient: EndoPatient) -> None:
        if active_session(self.db, patient.phone):
            self._reply(patient, "in_progress")
            return
        start_session(self.db, patient.phone)
        self.db.commit()
        send_first_question(patient.phone, patient.lang)

    def _answer(self, patient: EndoPatient, text: str, message_id: Optional[str]) -> None:
        session = active_session(self.db, patient.phone)
        if not session:
            self._reply(patient, "no_session", code=at_client.ussd_code())
            return
        session.last_message_id = (message_id or "")[:64] or None

        # All questions already answered but saving failed earlier: try again.
        if (session.current_step >= len(SYMPTOM_FLOW)
                or any(session.data.get("red_flags", {}).values())):
            self.db.commit()
            self._complete(patient, session)
            return

        step = SYMPTOM_FLOW[session.current_step]
        value = parse_reply(step, text)
        if value is None:
            self._invalid(patient, session, step)
            return

        data = {"answers": dict(session.data.get("answers", {})),
                "red_flags": dict(session.data.get("red_flags", {}))}
        data[step["group"]][step["key"]] = value
        session.data = data
        session.current_step += 1
        self.db.commit()

        urgent = step["group"] == "red_flags" and value is True
        if urgent or session.current_step >= len(SYMPTOM_FLOW):
            self._complete(patient, session)
        else:
            next_step = SYMPTOM_FLOW[session.current_step]
            at_client.send_sms(patient.phone, format_question(next_step, patient.lang))

    def _invalid(self, patient: EndoPatient, session: EndoSmsSession, step: dict) -> None:
        session.invalid_count += 1
        if session.invalid_count >= MAX_INVALID:
            session.status = "cancelled"
            self.db.commit()
            self._reply(patient, "too_many_invalid", code=at_client.ussd_code())
            return
        self.db.commit()
        hint = INVALID_HINT.get(patient.lang, INVALID_HINT["en"])
        at_client.send_sms(patient.phone, hint + format_question(step, patient.lang))

    def _complete(self, patient: EndoPatient, session: EndoSmsSession) -> None:
        """Run the assessment, store the ref code and text the result."""
        answers = dict(session.data.get("answers", {}))
        asked = session.data.get("red_flags", {})
        # An early exit leaves later red flags unasked; the backend expects all four.
        red_flags = {key: bool(asked.get(key, False)) for key in RED_FLAG_KEYS}
        urgent = any(red_flags.values())

        try:
            assessment_db = models.SessionLocal()
            try:
                result = run_assessment(assessment_db, "ussd", answers, red_flags, patient.phone)
                assessment_db.commit()
                ref = str(get_field(result, "ref_code") or "")
                level = get_field(result, "level")
                level = str(getattr(level, "value", level))
                urgent = urgent or bool(get_field(result, "urgent"))
            finally:
                assessment_db.close()
            if not ref:
                raise ValueError("no ref_code in assessment result")
        except Exception as exc:  # exception text can contain answers: log the type only
            logger.error("Assessment failed for %s: %s",
                         at_client.mask_phone(patient.phone), type(exc).__name__)
            # An urgent patient must be told to seek care even if saving failed.
            self._reply(patient, "urgent_unsaved" if urgent else "save_failed")
            return

        if urgent:
            level = "urgent"
        session.data = {**session.data, "ref_code": ref, "level": level}
        session.status = "completed"
        patient.last_ref_code = ref
        self.db.commit()

        if urgent:
            self._reply(patient, "urgent", ref=ref)
        else:
            steps = NEXT_STEP.get(patient.lang, NEXT_STEP["en"])
            names = LEVEL_NAMES.get(patient.lang, LEVEL_NAMES["en"])
            self._reply(patient, "result", ref=ref, step=steps.get(level, steps["moderate"]),
                        label=names.get(level, level))
