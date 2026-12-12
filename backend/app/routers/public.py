"""Public endpoints: health, config, questions, assessments and PDF report."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.channels import models as channel_models
from app.channels.conversation import find_patient
from app.channels.lockout import check_pin
from app.db import get_db
from app.models import Assessment
from app.questions import QUESTIONS
from app.schemas import AssessmentRequest, AssessmentResult, DeleteRequest
from app.services.assessment import run_assessment, to_result
from app.services.ml import ModelUnavailable
from app.services.privacy import delete_assessment
from app.services.ratelimit import create_limiter, limit, lookup_limiter
from app.services.refcode import normalise_ref
from app.services.report import build_pdf

router = APIRouter()

# Set by main.py once the channel routers have (or have not) loaded.
_config_flags: dict[str, bool] = {"sms_enabled": False, "ussd_enabled": False}


def set_config_flags(sms: bool, ussd: bool) -> None:
    _config_flags["sms_enabled"] = sms
    _config_flags["ussd_enabled"] = ussd


def _find(db: Session, ref_code: str) -> Assessment:
    """Accepts any case, with or without the dashes; 404 if missing or not a ref code."""
    ref = normalise_ref(ref_code)
    row = db.query(Assessment).filter(Assessment.ref_code == ref).first() if ref else None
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


@router.post("/assessments", status_code=201, response_model=AssessmentResult,
             dependencies=[Depends(limit(create_limiter))])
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


@router.get("/assessments/{ref_code}", response_model=AssessmentResult,
            dependencies=[Depends(limit(lookup_limiter))])
def get_assessment(ref_code: str, db: Session = Depends(get_db)):
    return to_result(_find(db, ref_code))


@router.get("/assessments/{ref_code}/report.pdf", dependencies=[Depends(limit(lookup_limiter))])
def get_report(ref_code: str, db: Session = Depends(get_db)):
    row = _find(db, ref_code)
    return Response(
        content=build_pdf(to_result(row)),
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="endosignal-{row.ref_code}.pdf"'},
    )


@router.delete("/assessments/{ref_code}", dependencies=[Depends(limit(lookup_limiter))])
def delete_one(ref_code: str, body: DeleteRequest, db: Session = Depends(get_db)) -> dict:
    """Delete one check. The ref code must be typed again to confirm; a check made by
    USSD also needs that phone's PIN (with the same lockout as USSD login)."""
    row = _find(db, ref_code)
    if normalise_ref(body.confirm_ref_code) != row.ref_code:
        raise HTTPException(status_code=422, detail="Type the reference code again to confirm.")
    if row.phone:
        channel_models.init_channel_tables()
        patient = find_patient(db, row.phone)
        if patient:
            if not body.pin:
                raise HTTPException(status_code=403, detail="Enter your USSD PIN to delete this check.")
            outcome = check_pin(db, patient, body.pin)
            if outcome == "locked":
                raise HTTPException(status_code=429, detail="Too many wrong PINs. Try again in 30 minutes.")
            if outcome == "wrong":
                raise HTTPException(status_code=403, detail="Incorrect PIN.")
    delete_assessment(db, row)
    return {"status": "deleted"}
