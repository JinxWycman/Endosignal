"""End-to-end tests of the channels. No network, no real SMS, no real backend needed.

Run from the backend/ folder:  python -m pytest app/channels/tests -q
These tests use their own temporary database, so they stay valid after the merge.
"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.channels import at_client, conversation, flows, models, sms, ussd, ussd_menu

PHONE = "+254711000000"


class Harness:
    """A client plus everything the channels sent or asked the backend to do."""

    def __init__(self, client, session_factory):
        self.client = client
        self.db = session_factory
        self.sent: list[tuple[str, str]] = []
        self.assessments: list[tuple[str, dict, dict, str]] = []
        self.fail_assessment = False
        self._ids = 0

    def run_assessment(self, db, channel, answers, red_flags, phone):
        if self.fail_assessment:
            raise RuntimeError("backend down")
        self.assessments.append((channel, answers, red_flags, phone))
        urgent = any(red_flags.values())
        return {"ref_code": f"ES-7KQ{len(self.assessments) + 1}", "urgent": urgent,
                "level": "urgent" if urgent else "high"}

    def ussd(self, text, session_id="s1", phone=PHONE):
        response = self.client.post("/api/channels/ussd", data={
            "sessionId": session_id, "serviceCode": "*384*1#",
            "phoneNumber": phone, "text": text,
        })
        assert response.status_code == 200
        return response.text

    def sms(self, text, message_id=None, phone=PHONE):
        self._ids += 1
        response = self.client.post("/api/channels/sms/incoming", data={
            "from": phone, "text": text, "id": message_id or f"m{self._ids}",
        })
        assert response.json() == {"status": "received"}

    def register(self, lang="1"):
        return self.ussd(f"1*{lang}*1234*1234*1")

    def last_sms(self):
        return self.sent[-1][1]

    def sessions(self):
        with self.db() as db:
            return db.query(models.EndoSmsSession).order_by(models.EndoSmsSession.id).all()


@pytest.fixture
def h(tmp_path, monkeypatch):
    for name in ("USSD_SERVICE_CODE", "CHANNELS_WEBHOOK_SECRET", "AT_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}",
                           connect_args={"check_same_thread": False})
    factory = sessionmaker(bind=engine, autoflush=False)
    monkeypatch.setattr(models, "engine", engine)
    monkeypatch.setattr(models, "SessionLocal", factory)
    monkeypatch.setattr(models, "_tables_ready", False)
    conversation.reset_memory()
    ussd.reset_memory()

    def get_db():
        with factory() as db:
            yield db

    app = FastAPI()
    app.include_router(ussd.router, prefix="/api/channels/ussd")
    app.include_router(sms.router, prefix="/api/channels/sms")
    app.dependency_overrides[models.get_db] = get_db

    harness = Harness(TestClient(app), factory)
    monkeypatch.setattr(at_client, "send_sms",
                        lambda phone, message, from_=None: harness.sent.append((phone, message)))
    monkeypatch.setattr(conversation, "run_assessment", harness.run_assessment)
    yield harness
    engine.dispose()


VALID_ANSWERS = ["2", "2", "2", "2", "27", "7.5", "1", "1", "2", "1",
                 "1", "2", "1", "2", "2", "2", "4"]


def test_register_via_ussd(h):
    assert h.ussd("").startswith("CON Karibu ENDOSIGNAL")
    assert h.ussd("1") == ussd_menu.CHOOSE_LANGUAGE
    assert h.ussd("1*1") == "CON Create a 4-digit PIN"
    assert h.ussd("1*1*1234") == "CON Confirm your PIN"
    assert "I agree" in h.ussd("1*1*1234*1234")
    assert h.sent == []
    assert h.ussd("1*1*1234*1234*1").startswith("END Registered!")
    assert h.last_sms().startswith("ENDOSIGNAL symptom check (17 short questions)")
    with h.db() as db:
        patient = db.query(models.EndoPatient).one()
        assert patient.phone == PHONE and "1234" not in patient.pin_hash.split("$")


def test_ussd_replay_does_not_repeat(h):
    first = h.register()
    assert h.register() == first
    ussd.reset_memory()  # as after a server restart
    assert h.register() == first
    assert len(h.sent) == 1 and len(h.sessions()) == 1


@pytest.mark.parametrize("text,expected", [
    ("1*1*12a4", "END PIN must be 4 digits"),
    ("1*1*1234*9999", "END PINs do not match"),
    ("1*1*1234*1234*2", "END Thank you"),
    ("1*3", "END Invalid option"),
    ("9", "END Invalid option"),
    ("2", "END Phone not registered"),
])
def test_ussd_rejections(h, text, expected):
    assert h.ussd(text).startswith(expected)
    assert h.sent == []


def test_login_menu(h):
    h.register()
    assert h.ussd("1", "s2").startswith("END Phone already registered")
    assert h.ussd("2", "s3") == "CON Enter your 4-digit PIN"
    assert h.ussd("2*0000", "s4") == "END Incorrect PIN."
    assert h.ussd("2*1234", "s5").startswith("CON ENDOSIGNAL Menu")
    assert h.ussd("2*1234*2", "s5") == "END No results yet."
    assert h.ussd("2*1234*1", "s6").startswith("END You already have")
    h.sms("STOP")
    assert h.ussd("2*1234*1", "s7").startswith("END Your symptom check has started")
    assert h.last_sms().startswith("ENDOSIGNAL symptom check")


def test_full_conversation(h):
    h.register()
    for reply in VALID_ANSWERS:
        h.sms(reply)

    [(channel, answers, red_flags, phone)] = h.assessments
    assert (channel, phone) == ("ussd", PHONE)
    assert len(answers) == 13 and len(red_flags) == 4
    assert answers["age"] == 27 and answers["chronic_pain_level"] == 7.5
    assert answers["disabling_period_pain"] == 1 and answers["pain_during_sex"] == 0
    assert answers["days_missed_per_month"] == 4
    assert not any(red_flags.values())
    assert len(h.sent) == 18  # 17 questions + result
    assert "Ref ES-7KQ2" in h.last_sms() and "gynaecology review" in h.last_sms()
    assert h.sessions()[0].status == "completed"
    assert h.ussd("2*1234*2", "s9") == (
        "END Last result: Higher likelihood. Ref ES-7KQ2. Show this code to your clinician.")
    h.sms("status")
    assert h.last_sms().startswith("Last result: Higher likelihood. Ref ES-7KQ2")


@pytest.mark.parametrize("position", range(4))
def test_red_flag_early_exit(h, position):
    h.register()
    for _ in range(position):
        h.sms("2")
    h.sms("1")

    [(_, answers, red_flags, _)] = h.assessments
    assert answers == {}
    assert sum(red_flags.values()) == 1 and len(red_flags) == 4
    assert "nearest health facility TODAY" in h.last_sms() and "ES-7KQ2" in h.last_sms()
    assert h.sessions()[0].status == "completed"


def test_red_flag_advice_sent_even_if_backend_fails(h):
    h.register()
    h.fail_assessment = True
    h.sms("1")
    assert "nearest health facility TODAY" in h.last_sms()
    assert h.sessions()[0].status == "active"
    h.fail_assessment = False
    h.sms("1")  # retry
    assert "ES-7KQ2" in h.last_sms() and h.sessions()[0].status == "completed"


def test_failed_save_can_be_retried(h):
    h.register()
    h.fail_assessment = True
    for reply in VALID_ANSWERS:
        h.sms(reply)
    assert "reply 1" in h.last_sms().lower()
    h.fail_assessment = False
    h.sms("1")
    assert "Ref ES-7KQ2" in h.last_sms()
    assert h.assessments[0][1]["days_missed_per_month"] == 4


def test_invalid_replies_cancel_after_three(h):
    h.register()
    for _ in range(4):
        h.sms("2")
    for bad in ("17", "abc"):
        h.sms(bad)
        assert h.last_sms().startswith("Invalid reply. (5/17)")
    assert h.sessions()[0].current_step == 4
    h.sms("50")
    assert h.last_sms().startswith("Too many invalid replies")
    assert h.sessions()[0].status == "cancelled"
    h.sms("25")
    assert h.last_sms().startswith("No active symptom check")


def test_stop_start_help(h):
    h.register()
    h.sms("help")
    assert h.last_sms().startswith("ENDOSIGNAL commands")
    h.sms("start")
    assert h.last_sms().startswith("You already have")
    h.sms("Stop")
    assert h.last_sms().startswith("Your symptom check is cancelled")
    h.sms("START")
    assert h.last_sms().startswith("ENDOSIGNAL symptom check")
    assert [s.status for s in h.sessions()] == ["cancelled", "active"]


def test_duplicate_message_is_ignored(h):
    h.register()
    h.sms("2", message_id="same")
    h.sms("2", message_id="same")
    conversation.reset_memory()  # as after a server restart
    h.sms("2", message_id="same")
    assert h.sessions()[0].current_step == 1 and len(h.sent) == 2


def test_expired_session_is_inactive(h):
    h.register()
    with h.db() as db:
        session = db.query(models.EndoSmsSession).one()
        session.expires_at = models.utcnow() - models.timedelta(minutes=1)
        db.commit()
    h.sms("2")
    assert h.last_sms().startswith("No active symptom check")
    assert h.sessions()[0].status == "expired"


def test_unregistered_is_told_once_and_blank_ignored(h):
    h.sms("hello")
    h.sms("hello again")
    h.sms("   ")
    assert len(h.sent) == 1 and h.last_sms().startswith("Phone not registered")


def test_swahili(h):
    assert h.register(lang="2").startswith("END Umesajiliwa")
    assert "1. Ndiyo 2. Hapana" in h.last_sms()
    assert h.ussd("", "s2").endswith("3. Kuhusu")


def test_incoming_accepts_json(h):
    h.register()
    h.client.post("/api/channels/sms/incoming",
                  json={"phoneNumber": "0711000000", "text": "2", "id": "j1"})
    assert h.sessions()[0].current_step == 1


def _store_assessment(h, ref_code, phone=None):
    """A minimal real assessments row in the harness database."""
    from app.models import Assessment
    Assessment.__table__.create(bind=h.db.kw["bind"], checkfirst=True)
    with h.db() as db:
        db.add(Assessment(ref_code=ref_code, channel="ussd", answers={}, red_flags={},
                          urgent=False, urgent_reasons=[], level="high", probability=0.8,
                          top_factors=[], advice="x", clinician_suggestions=[], phone=phone))
        db.commit()


def test_send_ref_code(h):
    _store_assessment(h, "ES-7KQ2-ABCD")
    ok = h.client.post("/api/channels/sms/send",
                       json={"ref_code": "es7kq2abcd", "phone": "0711 000 000"})
    assert ok.json() == {"status": "queued"}
    assert h.sent[0][0] == PHONE and "ES-7KQ2-ABCD" in h.last_sms()
    for body in ({"ref_code": "ES-0000", "phone": PHONE},
                 {"ref_code": "ES-7KQ2-ABCD", "phone": "12345"}):
        response = h.client.post("/api/channels/sms/send", json=body)
        assert response.status_code == 422 and isinstance(response.json()["detail"], str)
    # A well-formed code that does not exist is refused before anything is queued.
    missing = h.client.post("/api/channels/sms/send", json={"ref_code": "ES-ZZZZ-ZZZZ", "phone": PHONE})
    assert missing.status_code == 404 and len(h.sent) == 1


def test_send_ref_code_rate_limits(h):
    _store_assessment(h, "ES-7KQ2-ABCD")
    body = {"ref_code": "ES-7KQ2-ABCD", "phone": PHONE}
    codes = [h.client.post("/api/channels/sms/send", json=body).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]  # 3 per phone per hour
    other = {"ref_code": "ES-7KQ2-ABCD", "phone": "0722000000"}
    codes = [h.client.post("/api/channels/sms/send", json=other).status_code for _ in range(2)]
    assert codes == [200, 429]  # 5 per IP per minute (4 calls already made)
    limited = h.client.post("/api/channels/sms/send", json=other)
    assert "Retry-After" in limited.headers and isinstance(limited.json()["detail"], str)


def test_pin_lockout_survives_restart(h):
    h.register()
    for attempt in range(4):
        assert h.ussd("2*0000", f"w{attempt}") == "END Incorrect PIN."
    locked = h.ussd("2*0000", "w4")
    assert "locked for 30 minutes" in locked and "temporary" in locked
    ussd.reset_memory()  # a restart clears memory, not the lock
    assert "locked" in h.ussd("2", "w5")
    assert "locked" in h.ussd("2*1234", "w6")  # even the right PIN
    with h.db() as db:  # 30 minutes later
        row = db.query(models.EndoPinAttempt).one()
        row.locked_until = models.utcnow() - __import__("datetime").timedelta(seconds=1)
        db.commit()
    assert h.ussd("2*1234", "w7").startswith("CON ENDOSIGNAL Menu")


def test_correct_pin_resets_wrong_count(h):
    h.register()
    for attempt in range(4):
        h.ussd("2*0000", f"a{attempt}")
    assert h.ussd("2*1234", "ok").startswith("CON")
    for attempt in range(4):
        assert h.ussd("2*0000", f"b{attempt}") == "END Incorrect PIN."


def test_delete_my_data(h):
    h.register()
    _store_assessment(h, "ES-7KQ2-ABCD", phone=PHONE)
    assert "3. Delete my data" in h.ussd("2*1234", "d1")
    assert h.ussd("2*1234*3", "d2").startswith("CON Delete your registration")
    assert h.ussd("2*1234*3*2", "d3") == "END Thank you for using ENDOSIGNAL."
    assert h.ussd("2*1234*3*1", "d4").startswith("END Your data has been deleted")
    from app.models import Assessment
    with h.db() as db:
        assert db.query(models.EndoPatient).count() == 0
        assert db.query(models.EndoSmsSession).count() == 0
        kept = db.query(Assessment).one()  # anonymised, kept for statistics
        assert kept.phone is None and kept.ref_code == "ES-7KQ2-ABCD"
    assert h.ussd("2", "d5") == "END Phone not registered. Dial again and choose 1 to register."


def test_webhook_secret(h, monkeypatch):
    monkeypatch.setenv("CHANNELS_WEBHOOK_SECRET", "shh")
    url = "/api/channels/sms/delivery"
    assert h.client.post(url, data={"status": "Success"}).status_code == 401
    assert h.client.post(url, data={"status": "Success"},
                         headers={"X-Webhook-Secret": "shh"}).status_code == 200


def test_text_lengths(h):
    """One SMS per question, and USSD screens that fit on a handset (182 chars)."""
    for lang in ("en", "sw"):
        assert len(flows.first_message(lang)) <= 160
        for step in flows.SYMPTOM_FLOW:
            message = flows.INVALID_HINT[lang] + flows.format_question(step, lang)
            assert len(message) <= 160 and message.isascii(), message
        for key, text in ussd_menu._SCREENS[lang].items():
            shown = text.format(level="Uwezekano wa wastani", ref="ES-7KQ2-ABCD")[4:]
            assert len(shown) <= 182, (lang, key, len(shown))


def test_phone_helpers():
    for raw in ("+254711000000", "254711000000", "0711000000", " 254 711 000000"):
        assert at_client.normalise_phone(raw) == PHONE
    assert at_client.normalise_phone("+15551234567") is None
    assert at_client.mask_phone(PHONE) == "***000"
