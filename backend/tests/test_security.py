"""Phase 1: ref codes, rate limits, clinician accounts, audit log, data deletion."""
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from app.channels import models as channel_models
from app.channels.security import hash_pin
from app.config import settings
from app.db import SessionLocal
from app.main import app
from app.models import Assessment, AuditEvent, Clinician
from app.services import ratelimit
from app.services.refcode import normalise_ref
from create_clinician import create
from tests.test_api import HIGH, KEY, NO_FLAGS, _post


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


# --- reference codes -------------------------------------------------------

@pytest.mark.parametrize("raw, expected", [
    ("ES-ABCD-EFGH", "ES-ABCD-EFGH"),
    ("es-abcdefgh", "ES-ABCD-EFGH"),
    ("ESABCD-EFGH", "ES-ABCD-EFGH"),
    (" es-abcd efgh ", "ES-ABCD-EFGH"),
    ("ES-7KQ2", "ES-7KQ2"),        # legacy 4-character codes still work
    ("es7kq2", "ES-7KQ2"),
    ("ES-0000-AAAA", None),        # 0 is not in the alphabet
    ("ES-ABC", None),
    ("ES-ABCDE", None),
    ("XX-ABCD-EFGH", None),
    ("", None),
])
def test_normalise_ref(raw, expected):
    assert normalise_ref(raw) == expected


def test_lookup_accepts_dashless_and_legacy_codes(client):
    ref = _post(client, HIGH).json()["ref_code"]
    assert client.get(f"/api/assessments/{ref.replace('-', '').lower()}").json()["ref_code"] == ref
    with SessionLocal() as db:
        row = db.query(Assessment).filter(Assessment.ref_code == ref).one()
        row.ref_code = "ES-7KQ9"  # an old row
        db.commit()
    assert client.get("/api/assessments/es-7kq9").status_code == 200
    assert client.get("/api/assessments/not-a-code").status_code == 404


# --- rate limits -------------------------------------------------------------

def test_lookup_enumeration_is_rate_limited(client):
    codes = [client.get(f"/api/assessments/ES-ZZZZ-ZZ{c}{d}").status_code
             for c in "ABCD" for d in "ABCDEFGH"][:31]
    assert codes[:30] == [404] * 30 and codes[30] == 429
    res = client.get("/api/assessments/ES-ZZZZ-ZZZZ/report.pdf")  # same bucket
    assert res.status_code == 429 and isinstance(res.json()["detail"], str)
    assert int(res.headers["Retry-After"]) >= 1


def test_create_is_rate_limited(client):
    codes = [_post(client, HIGH).status_code for _ in range(11)]
    assert codes[:10] == [201] * 10 and codes[10] == 429


def test_limits_are_per_ip(client, monkeypatch):
    monkeypatch.setattr(settings, "TRUSTED_PROXY_HOPS", 1)
    for _ in range(30):
        client.get("/api/assessments/ES-ZZZZ-ZZZZ", headers={"X-Forwarded-For": "1.1.1.1"})
    blocked = client.get("/api/assessments/ES-ZZZZ-ZZZZ", headers={"X-Forwarded-For": "1.1.1.1"})
    assert blocked.status_code == 429
    # A forged left-hand entry does not help; a different real client IP is not blocked.
    forged = client.get("/api/assessments/ES-ZZZZ-ZZZZ", headers={"X-Forwarded-For": "9.9.9.9, 1.1.1.1"})
    assert forged.status_code == 429
    other = client.get("/api/assessments/ES-ZZZZ-ZZZZ", headers={"X-Forwarded-For": "2.2.2.2"})
    assert other.status_code == 404


def test_rate_limiter_window():
    limiter = ratelimit.RateLimiter("t", 2, 0.2)
    assert limiter.hit("k") == 0 and limiter.hit("k") == 0 and limiter.hit("k") > 0
    import time
    time.sleep(0.3)  # generous: Windows timers tick every ~15 ms
    assert limiter.hit("k") == 0


# --- clinician accounts and audit ---------------------------------------------

def _audit(action=None):
    with SessionLocal() as db:
        q = db.query(AuditEvent)
        if action:
            q = q.filter(AuditEvent.action == action)
        return q.order_by(AuditEvent.id).all()


def test_personal_clinician_key_and_audit(client):
    ref = _post(client, HIGH).json()["ref_code"]
    clinician_id, key = create("Test Clinician", "Demo County Hospital A")
    headers = {"X-Clinician-Key": key}

    assert client.get("/api/clinician/queue", headers=headers).status_code == 200
    assert client.get(f"/api/clinician/assessments/{ref}", headers=headers).json()["ref_code"] == ref
    patched = client.patch(f"/api/clinician/assessments/{ref}", json={"status": "reviewed"}, headers=headers)
    assert patched.status_code == 200

    mine = [(e.action, e.ref_code) for e in _audit() if e.clinician_id == clinician_id]
    assert mine == [("view_queue", None), ("view_case", ref), ("update_status", ref)]
    # The audit table holds no answers or phone numbers.
    assert {c.name for c in AuditEvent.__table__.columns} == {"id", "clinician_id", "action", "ref_code", "created_at"}

    with SessionLocal() as db:
        stored = db.get(Clinician, clinician_id)
        assert key.split(".", 1)[1] not in stored.key_hash
        stored.active = False
        db.commit()
    assert client.get("/api/clinician/queue", headers=headers).status_code == 401


def test_wrong_and_malformed_clinician_keys(client):
    _, key = create("Other", None)
    key_id = key.split(".")[0]
    for bad in (f"{key_id}.wrong", key_id, ".", "x.y", ""):
        assert client.get("/api/clinician/queue", headers={"X-Clinician-Key": bad}).status_code == 401


def test_demo_key_only_in_demo_mode(client, monkeypatch):
    assert client.get("/api/clinician/queue", headers=KEY).status_code == 200
    assert _audit("view_queue")[-1].clinician_id is None  # demo key = no clinician id
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    assert client.get("/api/clinician/queue", headers=KEY).status_code == 401


def test_create_clinician_cli_prints_key_once(tmp_path):
    env = {"DATABASE_URL": f"sqlite:///{tmp_path / 'cli.db'}", "PATH": "", "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", "")}
    out = subprocess.run([sys.executable, "create_clinician.py", "Dr Demo", "--facility", "Demo Clinic"],
                         capture_output=True, text=True, env=env, check=True).stdout
    assert "Created clinician 1." in out and "Personal key" in out


# --- patient deletion -----------------------------------------------------------

def _delete(client, ref, confirm, pin=None):
    body = {"confirm_ref_code": confirm, **({"pin": pin} if pin else {})}
    return client.request("DELETE", f"/api/assessments/{ref}", json=body)


def test_delete_web_check_needs_confirmation(client):
    ref = _post(client, HIGH).json()["ref_code"]
    assert _delete(client, ref, "ES-AAAA-AAAA").status_code == 422
    assert client.get(f"/api/assessments/{ref}").status_code == 200
    assert _delete(client, ref, ref.replace("-", "").lower()).json() == {"status": "deleted"}
    assert client.get(f"/api/assessments/{ref}").status_code == 404
    assert _delete(client, ref, ref).status_code == 404


def test_delete_ussd_check_needs_pin_with_lockout(client):
    phone = "+254711999000"
    ref = _post(client, HIGH).json()["ref_code"]
    channel_models.init_channel_tables()
    with SessionLocal() as db:
        db.query(Assessment).filter(Assessment.ref_code == ref).one().phone = phone
        db.add(channel_models.EndoPatient(phone=phone, pin_hash=hash_pin("4321"), lang="en",
                                          consent_at=channel_models.utcnow(), last_ref_code=ref))
        db.commit()

    assert _delete(client, ref, ref).status_code == 403            # no PIN
    assert _delete(client, ref, ref, pin="0000").status_code == 403
    assert _delete(client, ref, ref, pin="4321").json() == {"status": "deleted"}
    with SessionLocal() as db:
        patient = db.query(channel_models.EndoPatient).filter_by(phone=phone).one()
        assert patient.last_ref_code is None

    ref2 = _post(client, HIGH).json()["ref_code"]
    with SessionLocal() as db:
        db.query(Assessment).filter(Assessment.ref_code == ref2).one().phone = phone
        db.commit()
    codes = [_delete(client, ref2, ref2, pin="0000").status_code for _ in range(4)]
    assert codes == [403, 403, 403, 403]  # the earlier right PIN reset the count
    assert _delete(client, ref2, ref2, pin="0000").status_code == 429  # 5th wrong: locked
    assert _delete(client, ref2, ref2, pin="4321").status_code == 429  # locked even when right
    with SessionLocal() as db:
        db.query(channel_models.EndoPinAttempt).delete()
        db.query(channel_models.EndoPatient).filter_by(phone=phone).delete()
        db.commit()
