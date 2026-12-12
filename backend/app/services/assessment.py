"""run_assessment: the SINGLE entry point for scoring and saving an assessment.

Called by the web route (POST /api/assessments) and by the USSD/SMS channel.
Red flags are checked by rules first; if any is true the model is skipped, so
`answers` may be empty or partial on that path (USSD urgent early exit).
"""
from datetime import timezone

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Assessment
from app.schemas import AssessmentResult
from app.services import ml
from app.services.refcode import unique_ref_code
from app.services.rules import check_red_flags

DISCLAIMER = " This is not a diagnosis."

ADVICE = {
    "urgent": "Some of your answers need urgent attention. Please go to the nearest health facility today.",
    "high": "Your symptom pattern suggests a gynaecology assessment. Take your report to a clinician.",
    "moderate": "Some of your symptoms are worth discussing with a clinician. Take your report to your next visit.",
    # Never an all-clear: a lower estimate does not mean the pain is normal.
    "low": "Your answers match fewer of the common signs. Pain that affects your life is not normal: please see a clinician.",
}

# Patient-facing labels (display only). The API keeps low | moderate | high | urgent.
# The web (frontend/lib/i18n.ts), SMS (channels/flows.py) and PDF use this wording.
LEVEL_LABELS = {
    "low": "Lower likelihood",
    "moderate": "Moderate likelihood",
    "high": "Higher likelihood",
    "urgent": "Urgent",
}

# Phrased as suggestions for the clinician, never as diagnoses.
BASE_SUGGESTIONS = {
    "urgent": ["Assess same day: consider ectopic pregnancy, pelvic infection or haemorrhage as indicated"],
    "high": ["Consider gynaecology referral", "Consider pelvic ultrasound"],
    "moderate": ["Review symptom diary over 2–3 cycles", "Consider trial of first-line pain management"],
    "low": [],
}

# Extra suggestions when a factor is among the top contributors.
FACTOR_SUGGESTIONS = {
    "pain_passing_urine_or_stool": "Ask about bowel/bladder involvement",
    "infertility": "Discuss fertility concerns and referral options",
    "disabling_period_pain": "Assess impact on daily life, work and school",
    "pain_during_sex": "Ask about deep pain during or after sex",
    "heavy_bleeding": "Consider checking for anaemia",
}


def level_for(probability: float) -> str:
    """low < RISK_LOW_MAX <= moderate < RISK_HIGH_MIN <= high (defaults 0.35 and 0.60)."""
    if probability < settings.RISK_LOW_MAX:
        return "low"
    if probability < settings.RISK_HIGH_MIN:
        return "moderate"
    return "high"


def run_assessment(
    db: Session,
    channel: str,
    answers: dict,
    red_flags: dict,
    phone: str | None = None,
) -> AssessmentResult:
    """Score, save and return one assessment. `phone` is stored but never returned."""
    urgent, urgent_reasons = check_red_flags(red_flags)

    if urgent:
        level, probability, top_factors = "urgent", None, []
    else:
        # Raises ml.ModelUnavailable if no model is trained; never invent a score.
        probability, top_factors = ml.predict(answers)
        level = level_for(probability)

    suggestions = list(BASE_SUGGESTIONS[level])
    for factor in top_factors:
        extra = FACTOR_SUGGESTIONS.get(factor["feature"])
        if extra and extra not in suggestions:
            suggestions.append(extra)

    row = Assessment(
        ref_code=unique_ref_code(db),
        channel=channel,
        answers=answers,
        red_flags=red_flags,
        urgent=urgent,
        urgent_reasons=urgent_reasons,
        level=level,
        probability=probability,
        top_factors=top_factors,
        advice=ADVICE[level] + DISCLAIMER,
        clinician_suggestions=suggestions,
        status="new",
        phone=phone,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return to_result(row)


def to_result(row: Assessment) -> AssessmentResult:
    """Convert a DB row to the contract shape. Never includes the phone number."""
    created_at = row.created_at
    if created_at is not None and created_at.tzinfo is None:
        # SQLite drops the timezone; values are always stored in UTC.
        created_at = created_at.replace(tzinfo=timezone.utc)
    return AssessmentResult(
        ref_code=row.ref_code,
        channel=row.channel,
        created_at=created_at,
        urgent=row.urgent,
        urgent_reasons=row.urgent_reasons or [],
        level=row.level,
        probability=row.probability,
        top_factors=row.top_factors or [],
        advice=row.advice,
        clinician_suggestions=row.clinician_suggestions or [],
        answers=row.answers or {},
        red_flags=row.red_flags or {},
        status=row.status,
    )

