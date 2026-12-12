"""Phase 2: one source of question wording, patient-facing labels, thresholds, strengths."""
import base64
import re
import zlib
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.channels import flows
from app.config import Settings, settings
from app.main import app
from app.questions import QUESTIONS
from app.schemas import STRONG_IMPACT, AssessmentResult, TopFactor, strength_for
from app.services import assessment
from app.services.report import build_pdf
from tests.test_api import HIGH, LOW, _post

FRONTEND = Path(__file__).resolve().parents[2] / "frontend" / "lib"
REF = "ES-7KQ2-ABCD"


def _ascii(text: str) -> str:
    return text.replace("\u2013", "-")


# --- one source of truth for question wording -----------------------------------

@pytest.mark.parametrize("lang", ["en", "sw"])
def test_sms_wording_matches_web(lang):
    """The SMS sends exactly the web question (only the en dash becomes '-')."""
    for q in QUESTIONS:
        assert q[f"sms_{lang}"] == _ascii(q[f"text_{lang}"]), q["key"]
    flow = {step["key"]: step[f"q_{lang}"] for step in flows.SYMPTOM_FLOW}
    assert flow == {q["key"]: q[f"sms_{lang}"] for q in QUESTIONS}


def test_previous_wording_differences_are_gone():
    by_key = {step["key"]: step for step in flows.SYMPTOM_FLOW}
    family = by_key["family_history"]["q_en"]
    assert "endometriosis" in family and "severe period pain" not in family
    assert "during or after" in by_key["pain_during_sex"]["q_en"]
    assert "wakati au baada" in by_key["pain_during_sex"]["q_sw"]


def test_flow_has_no_question_texts_of_its_own():
    source = Path(flows.__file__).read_text(encoding="utf-8")
    for q in QUESTIONS:
        assert q["sms_en"] not in source and q["sms_sw"] not in source


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_every_sms_question_fits_one_sms(lang):
    first = flows.first_message(lang)
    assert len(first) <= 160 and first.isascii()
    for step in flows.SYMPTOM_FLOW:
        message = flows.INVALID_HINT[lang] + flows.format_question(step, lang)  # longest form
        assert len(message) <= 160 and message.isascii(), (step["key"], len(message))


def test_frontend_fallback_questions_match_backend():
    source = (FRONTEND / "questions.ts").read_text(encoding="utf-8")
    for q in QUESTIONS:
        assert f'"text_en": "{q["text_en"]}"' in source, q["key"]
        assert f'"text_sw": "{q["text_sw"]}"' in source, q["key"]


# --- result labels and advice ---------------------------------------------------------

LABELS_EN = {"low": "Lower likelihood", "moderate": "Moderate likelihood",
             "high": "Higher likelihood", "urgent": "Urgent"}


def test_labels_are_the_same_in_every_channel():
    assert assessment.LEVEL_LABELS == LABELS_EN
    assert flows.LEVEL_NAMES["en"] == LABELS_EN
    i18n = (FRONTEND / "i18n.ts").read_text(encoding="utf-8")
    names = re.findall(r"levelNames: \{([^}]*)\}", i18n)
    assert len(names) == 2
    for block, lang in zip(names, ("en", "sw")):
        parsed = dict(re.findall(r'(\w+): "([^"]*)"', block))
        assert parsed == flows.LEVEL_NAMES[lang], lang


def test_low_advice_is_never_an_all_clear():
    for text in (assessment.ADVICE["low"], flows.NEXT_STEP["en"]["low"]):
        assert "not normal" in text and "see a clinician" in text
    i18n = (FRONTEND / "i18n.ts").read_text(encoding="utf-8")
    assert "Pain that affects your life is not normal" in i18n


@pytest.mark.parametrize("lang", ["en", "sw"])
def test_result_sms_fits_and_says_not_a_diagnosis(lang):
    for level, step in flows.NEXT_STEP[lang].items():
        text = flows.sms_text(lang, "result", ref=REF, step=step, label=flows.LEVEL_NAMES[lang][level])
        assert len(text) <= 160 and text.isascii(), (level, len(text))
        assert flows.LEVEL_NAMES[lang][level] in text
    assert "diagnosis" in flows.sms_text("en", "result", ref=REF, step="x", label="y")


def test_api_advice_for_low_result():
    with TestClient(app) as client:
        body = _post(client, LOW).json()
    assert body["level"] == "low"
    assert "not normal" in body["advice"] and body["advice"].endswith("This is not a diagnosis.")


# --- factor strength (patients) vs numbers (clinicians) -------------------------------

def test_strength_cutoffs():
    assert strength_for(STRONG_IMPACT) == "a_lot"
    assert strength_for(STRONG_IMPACT - 0.001) == "somewhat"
    assert TopFactor(feature="x", label="X", impact=0.9).strength == "a_lot"
    # Old stored rows have no "strength": it is derived from impact.
    assert TopFactor.model_validate({"feature": "x", "label": "X", "impact": 0.1}).strength == "somewhat"


def test_api_returns_strength_and_impact():
    with TestClient(app) as client:
        factors = _post(client, HIGH).json()["top_factors"]
    assert factors and all(f["strength"] == strength_for(f["impact"]) for f in factors)


# --- thresholds from settings ---------------------------------------------------------

def test_threshold_defaults_unchanged():
    fresh = Settings(_env_file=None)
    assert (fresh.RISK_LOW_MAX, fresh.RISK_HIGH_MIN) == (0.35, 0.60)


def test_thresholds_come_from_settings(monkeypatch):
    assert [assessment.level_for(p) for p in (0.34, 0.35, 0.59, 0.60)] == ["low", "moderate", "moderate", "high"]
    monkeypatch.setattr(settings, "RISK_LOW_MAX", 0.2)
    monkeypatch.setattr(settings, "RISK_HIGH_MIN", 0.5)
    assert [assessment.level_for(p) for p in (0.19, 0.2, 0.49, 0.5)] == ["low", "moderate", "moderate", "high"]


@pytest.mark.parametrize("low, high", [(0.6, 0.35), (0, 0.5), (0.3, 1.0)])
def test_bad_thresholds_rejected(low, high):
    with pytest.raises(ValueError):
        Settings(_env_file=None, RISK_LOW_MAX=low, RISK_HIGH_MIN=high)


# --- PDF ---------------------------------------------------------------------------------

def _pdf_text(pdf: bytes) -> str:
    chunks = []
    for stream in re.findall(rb"\bstream\s(.*?)endstream", pdf, re.S):
        data = stream.strip()
        try:
            if data.endswith(b"~>"):  # ReportLab: ASCII85 then Flate
                data = base64.a85decode(data[:-2])
            chunks.append(zlib.decompress(data).decode("latin-1"))
        except (ValueError, zlib.error):
            pass
    return " ".join(chunks)


def test_pdf_has_labels_strengths_facility_section_and_disclaimer():
    result = AssessmentResult(
        ref_code=REF, channel="web", created_at=datetime.now(timezone.utc), urgent=False,
        urgent_reasons=[], level="high", probability=0.8,
        top_factors=[{"feature": "family_history", "label": "Family history", "impact": 0.9}],
        advice="Advice. This is not a diagnosis.", clinician_suggestions=[], answers=HIGH,
        red_flags={}, status="new",
    )
    text = _pdf_text(build_pdf(result))
    for expected in ("Higher likelihood", "Raised your result a lot", "Where to get checked",
                     "This is not a diagnosis"):
        assert expected in text, expected
    assert "0.900" not in text and "log-odds" not in text  # no numbers for patients
