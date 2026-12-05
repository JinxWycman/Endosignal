"""Public endpoints: health, config, questions, assessments and PDF report."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Assessment
from app.questions import QUESTIONS
from app.schemas import AssessmentRequest, AssessmentResult
from app.services.assessment import run_assessment, to_result
from app.services.ml import ModelUnavailable
from app.services.report import build_pdf

router = APIRouter()

# Set by main.py once the channel routers have (or have not) loaded.
_config_flags: dict[str, bool] = {"sms_enabled": False, "ussd_enabled": False}


def set_config_flags(sms: bool, ussd: bool) -> None:
    _config_flags["sms_enabled"] = sms
    _config_flags["ussd_enabled"] = ussd


def _find(db: Session, ref_code: str) -> Assessment:
    """Case-insensitive lookup; 404 if missing."""
    row = db.query(Assessment).filter(Assessment.ref_code == ref_code.strip().upper()).first()
    if not row:
        raise HTTPException(status_code=404, detail="Assessment not found")
    return row


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/config")
def config() -> dict:
    return dict(_config_flags)


@router.get("/questions")
def questions() -> list[dict]:
    return QUESTIONS


@router.post("/assessments", status_code=201, response_model=AssessmentResult)
def create_assessment(body: AssessmentRequest, db: Session = Depends(get_db)):
    try:
        return run_assessment(
            db,
            channel=body.channel,
            answers=body.answers.model_dump(),
            red_flags=body.red_flags.model_dump(),
        )
    except ModelUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/assessments/{ref_code}", response_model=AssessmentResult)
def get_assessment(ref_code: str, db: Session = Depends(get_db)):
    return to_result(_find(db, ref_code))


@router.get("/assessments/{ref_code}/report.pdf")
def get_report(ref_code: str, db: Session = Depends(get_db)):
    row = _find(db, ref_code)
    return Response(
        content=build_pdf(to_result(row)),
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="endosignal-{row.ref_code}.pdf"'},
    )
