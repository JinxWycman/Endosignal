"""Contract tests for the public and clinician endpoints.

Run from backend/:  python -m pytest tests -q
Uses a throwaway SQLite database; needs model.joblib (python train.py).
"""
import os
import tempfile

_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp.name}"
os.environ["CLINICIAN_KEY"] = "test-key"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

HIGH = {
    "age": 28, "chronic_pain_level": 8.5, "irregular_periods": 1, "infertility": 1,
    "hormone_abnormality": 1, "disabling_period_pain": 1, "pelvic_pain_between_periods": 1,
    "heavy_bleeding": 1, "pain_during_sex": 1, "pain_passing_urine_or_stool": 1,
    "bloating_or_nausea": 1, "family_history": 1, "days_missed_per_month": 5,
}
LOW = {**{k: 0 for k in HIGH}, "age": 22, "chronic_pain_level": 1.0}
NO_FLAGS = {"sudden_severe_pain": False, "missed_period_with_pain": False,
            "fever_with_pelvic_pain": False, "heavy_bleeding_with_dizziness": False}
KEY = {"X-Clinician-Key": "test-key"}


def _post(client, answers, red_flags=NO_FLAGS):
    return client.post("/api/assessments", json={"channel": "web", "answers": answers, "red_flags": red_flags})


def test_health_config_questions():
    with TestClient(app) as client:
        assert client.get("/api/health").json() == {"status": "ok"}
        assert client.get("/api/config").json() == {"sms_enabled": False, "ussd_enabled": False}
        questions = client.get("/api/questions").json()
        assert len(questions) == 17
        assert {q["section"] for q in questions} == {"about", "pain", "body", "life", "urgent"}


def test_high_assessment_and_lookup():
    with TestClient(app) as client:
        res = _post(client, HIGH)
        assert res.status_code == 201
        body = res.json()
        assert body["level"] == "high" and body["probability"] >= 0.60
        assert body["ref_code"].startswith("ES-") and len(body["ref_code"]) == 7
        assert 0 < len(body["top_factors"]) <= 4
        impacts = [f["impact"] for f in body["top_factors"]]
        assert impacts == sorted(impacts, reverse=True)
        assert body["advice"].endswith("This is not a diagnosis.")
        assert "Consider gynaecology referral" in body["clinician_suggestions"]
        assert "phone" not in body
        assert body["created_at"].endswith(("Z", "+00:00"))

        # Case-insensitive lookup and PDF
        got = client.get(f"/api/assessments/{body['ref_code'].lower()}")
        assert got.status_code == 200 and got.json()["ref_code"] == body["ref_code"]
        pdf = client.get(f"/api/assessments/{body['ref_code']}/report.pdf")
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


def test_low_assessment():
    with TestClient(app) as client:
        body = _post(client, LOW).json()
        assert body["level"] == "low" and body["probability"] < 0.35


def test_red_flag_skips_model():
    with TestClient(app) as client:
        body = _post(client, LOW, {**NO_FLAGS, "missed_period_with_pain": True}).json()
        assert body["urgent"] is True and body["level"] == "urgent"
        assert body["probability"] is None and body["top_factors"] == []
        assert "ectopic" in body["urgent_reasons"][0]


def test_validation_and_errors():
    with TestClient(app) as client:
        bad = _post(client, {**HIGH, "age": 60})
        assert bad.status_code == 422 and isinstance(bad.json()["detail"], str)
        assert _post(client, {**HIGH, "heavy_bleeding": 2}).status_code == 422
        missing = dict(HIGH)
        missing.pop("family_history")
        assert _post(client, missing).status_code == 422
        assert client.get("/api/assessments/ES-ZZZZ").status_code == 404


def test_clinician_queue_and_status():
    with TestClient(app) as client:
        _post(client, HIGH)
        _post(client, LOW, {**NO_FLAGS, "sudden_severe_pain": True})
        assert client.get("/api/clinician/queue").status_code == 401
        assert client.get("/api/clinician/queue", headers={"X-Clinician-Key": "wrong"}).status_code == 401

        queue = client.get("/api/clinician/queue", headers=KEY).json()
        assert queue[0]["urgent"] is True
        probs = [q["probability"] for q in queue if q["probability"] is not None]
        assert probs == sorted(probs, reverse=True)

        ref = queue[-1]["ref_code"]
        res = client.patch(f"/api/clinician/assessments/{ref}", json={"status": "reviewed"}, headers=KEY)
        assert res.status_code == 200 and res.json()["status"] == "reviewed"
        reviewed = client.get("/api/clinician/queue?status=reviewed", headers=KEY).json()
        assert ref in [q["ref_code"] for q in reviewed]
        bad = client.patch(f"/api/clinician/assessments/{ref}", json={"status": "done"}, headers=KEY)
        assert bad.status_code == 422
        assert client.patch("/api/clinician/assessments/ES-ZZZZ", json={"status": "new"}, headers=KEY).status_code == 404


def test_run_assessment_accepts_empty_answers_when_urgent():
    """USSD early exit: red flag true, no model answers collected."""
    from app.db import SessionLocal
    from app.services.assessment import run_assessment

    with TestClient(app):
        db = SessionLocal()
        try:
            result = run_assessment(db, "ussd", {}, {**NO_FLAGS, "fever_with_pelvic_pain": True}, "+254711000000")
            assert result.level == "urgent" and result.answers == {}
        finally:
            db.close()
