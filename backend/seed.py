"""
seed.py – Insert demo assessments for the clinician dashboard.
Run from the backend/ directory: python seed.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from app.db import SessionLocal, engine
from app.models import Base
from app.services.assessment import run_assessment

Base.metadata.create_all(bind=engine)

DEMOS = [
    # (channel, answers, red_flags, description)
    ("web", {
        "age": 28, "chronic_pain_level": 8.5, "irregular_periods": 1, "infertility": 1,
        "hormone_abnormality": 1, "disabling_period_pain": 1, "pelvic_pain_between_periods": 1,
        "heavy_bleeding": 1, "pain_during_sex": 1, "pain_passing_urine_or_stool": 1,
        "bloating_or_nausea": 1, "family_history": 1, "days_missed_per_month": 5,
    }, {"sudden_severe_pain": False, "missed_period_with_pain": False,
        "fever_with_pelvic_pain": False, "heavy_bleeding_with_dizziness": False}, "high web"),

    ("web", {
        "age": 34, "chronic_pain_level": 6.0, "irregular_periods": 1, "infertility": 0,
        "hormone_abnormality": 0, "disabling_period_pain": 1, "pelvic_pain_between_periods": 1,
        "heavy_bleeding": 0, "pain_during_sex": 1, "pain_passing_urine_or_stool": 0,
        "bloating_or_nausea": 1, "family_history": 0, "days_missed_per_month": 2,
    }, {"sudden_severe_pain": False, "missed_period_with_pain": False,
        "fever_with_pelvic_pain": False, "heavy_bleeding_with_dizziness": False}, "high web (pain-led)"),

    ("web", {
        "age": 22, "chronic_pain_level": 2.0, "irregular_periods": 0, "infertility": 0,
        "hormone_abnormality": 0, "disabling_period_pain": 0, "pelvic_pain_between_periods": 0,
        "heavy_bleeding": 0, "pain_during_sex": 0, "pain_passing_urine_or_stool": 0,
        "bloating_or_nausea": 1, "family_history": 0, "days_missed_per_month": 0,
    }, {"sudden_severe_pain": False, "missed_period_with_pain": False,
        "fever_with_pelvic_pain": False, "heavy_bleeding_with_dizziness": False}, "low web"),

    ("web", {
        "age": 30, "chronic_pain_level": 5.0, "irregular_periods": 0, "infertility": 0,
        "hormone_abnormality": 0, "disabling_period_pain": 0, "pelvic_pain_between_periods": 0,
        "heavy_bleeding": 1, "pain_during_sex": 0, "pain_passing_urine_or_stool": 0,
        "bloating_or_nausea": 0, "family_history": 0, "days_missed_per_month": 1,
    }, {"sudden_severe_pain": False, "missed_period_with_pain": True,
        "fever_with_pelvic_pain": False, "heavy_bleeding_with_dizziness": False}, "urgent missed period"),

    ("ussd", {
        "age": 25, "chronic_pain_level": 7.0, "irregular_periods": 1, "infertility": 0,
        "hormone_abnormality": 0, "disabling_period_pain": 1, "pelvic_pain_between_periods": 1,
        "heavy_bleeding": 1, "pain_during_sex": 0, "pain_passing_urine_or_stool": 1,
        "bloating_or_nausea": 1, "family_history": 1, "days_missed_per_month": 3,
    }, {"sudden_severe_pain": False, "missed_period_with_pain": False,
        "fever_with_pelvic_pain": False, "heavy_bleeding_with_dizziness": False}, "high ussd"),

    ("ussd", {
        "age": 40, "chronic_pain_level": 4.5, "irregular_periods": 1, "infertility": 1,
        "hormone_abnormality": 1, "disabling_period_pain": 0, "pelvic_pain_between_periods": 1,
        "heavy_bleeding": 0, "pain_during_sex": 1, "pain_passing_urine_or_stool": 0,
        "bloating_or_nausea": 0, "family_history": 0, "days_missed_per_month": 1,
    }, {"sudden_severe_pain": False, "missed_period_with_pain": False,
        "fever_with_pelvic_pain": False, "heavy_bleeding_with_dizziness": False}, "moderate ussd"),

    ("web", {
        "age": 19, "chronic_pain_level": 1.0, "irregular_periods": 0, "infertility": 0,
        "hormone_abnormality": 0, "disabling_period_pain": 0, "pelvic_pain_between_periods": 0,
        "heavy_bleeding": 0, "pain_during_sex": 0, "pain_passing_urine_or_stool": 0,
        "bloating_or_nausea": 0, "family_history": 0, "days_missed_per_month": 0,
    }, {"sudden_severe_pain": False, "missed_period_with_pain": False,
        "fever_with_pelvic_pain": False, "heavy_bleeding_with_dizziness": False}, "low web 2"),

    ("web", {
        "age": 32, "chronic_pain_level": 9.0, "irregular_periods": 1, "infertility": 1,
        "hormone_abnormality": 1, "disabling_period_pain": 1, "pelvic_pain_between_periods": 1,
        "heavy_bleeding": 1, "pain_during_sex": 1, "pain_passing_urine_or_stool": 1,
        "bloating_or_nausea": 1, "family_history": 1, "days_missed_per_month": 8,
    }, {"sudden_severe_pain": False, "missed_period_with_pain": False,
        "fever_with_pelvic_pain": False, "heavy_bleeding_with_dizziness": False}, "high web 2"),

    ("web", {
        "age": 27, "chronic_pain_level": 3.0, "irregular_periods": 0, "infertility": 0,
        "hormone_abnormality": 0, "disabling_period_pain": 0, "pelvic_pain_between_periods": 0,
        "heavy_bleeding": 0, "pain_during_sex": 0, "pain_passing_urine_or_stool": 0,
        "bloating_or_nausea": 1, "family_history": 1, "days_missed_per_month": 0,
    }, {"sudden_severe_pain": True, "missed_period_with_pain": False,
        "fever_with_pelvic_pain": False, "heavy_bleeding_with_dizziness": False}, "urgent sudden pain"),

    ("ussd", {
        "age": 36, "chronic_pain_level": 5.5, "irregular_periods": 1, "infertility": 0,
        "hormone_abnormality": 0, "disabling_period_pain": 1, "pelvic_pain_between_periods": 0,
        "heavy_bleeding": 1, "pain_during_sex": 0, "pain_passing_urine_or_stool": 0,
        "bloating_or_nausea": 1, "family_history": 0, "days_missed_per_month": 2,
    }, {"sudden_severe_pain": False, "missed_period_with_pain": False,
        "fever_with_pelvic_pain": False, "heavy_bleeding_with_dizziness": False}, "moderate ussd 2"),

    ("web", {
        "age": 45, "chronic_pain_level": 7.5, "irregular_periods": 1, "infertility": 1,
        "hormone_abnormality": 1, "disabling_period_pain": 1, "pelvic_pain_between_periods": 1,
        "heavy_bleeding": 0, "pain_during_sex": 1, "pain_passing_urine_or_stool": 1,
        "bloating_or_nausea": 0, "family_history": 1, "days_missed_per_month": 4,
    }, {"sudden_severe_pain": False, "missed_period_with_pain": False,
        "fever_with_pelvic_pain": False, "heavy_bleeding_with_dizziness": False}, "high web 3"),

    ("web", {
        "age": 23, "chronic_pain_level": 0.5, "irregular_periods": 0, "infertility": 0,
        "hormone_abnormality": 0, "disabling_period_pain": 0, "pelvic_pain_between_periods": 0,
        "heavy_bleeding": 0, "pain_during_sex": 0, "pain_passing_urine_or_stool": 0,
        "bloating_or_nausea": 0, "family_history": 0, "days_missed_per_month": 0,
    }, {"sudden_severe_pain": False, "missed_period_with_pain": False,
        "fever_with_pelvic_pain": False, "heavy_bleeding_with_dizziness": False}, "low web 3"),
]


def main():
    from app.models import Assessment

    db = SessionLocal()
    try:
        existing = db.query(Assessment).count()
        if existing and "--force" not in sys.argv:
            print(f"Database already has {existing} assessments; not seeding again. "
                  "Use `python seed.py --force` to add the demo set anyway.")
            return
        for channel, answers, red_flags, desc in DEMOS:
            result = run_assessment(db, channel, answers, red_flags)
            print(f"  [{desc}] ref={result.ref_code} level={result.level} prob={result.probability}")
        print(f"\nSeeded {len(DEMOS)} demo assessments.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
