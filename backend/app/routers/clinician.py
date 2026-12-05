"""Clinician endpoints. Every route requires the X-Clinician-Key header."""
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import case, nullslast
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import Assessment
from app.schemas import AssessmentResult, Status, StatusUpdate
from app.services.assessment import to_result


def require_clinician(x_clinician_key: str | None = Header(default=None)) -> None:
    """401 for a missing or wrong key (contract), compared in constant time."""
    if not x_clinician_key or not secrets.compare_digest(x_clinician_key, settings.CLINICIAN_KEY):
        raise HTTPException(status_code=401, detail="Invalid clinician key")


router = APIRouter(dependencies=[Depends(require_clinician)])


@router.get("/queue", response_model=list[AssessmentResult])
def get_queue(
    status: Status | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Urgent first, then probability desc (nulls last), then newest."""
    q = db.query(Assessment)
    if status:
        q = q.filter(Assessment.status == status)
    q = q.order_by(
        case((Assessment.urgent.is_(True), 0), else_=1),
        nullslast(Assessment.probability.desc()),
        Assessment.created_at.desc(),
    ).limit(limit)
    return [to_result(row) for row in q.all()]


@router.patch("/assessments/{ref_code}", response_model=AssessmentResult)
def update_status(ref_code: str, body: StatusUpdate, db: Session = Depends(get_db)):
    row = db.query(Assessment).filter(Assessment.ref_code == ref_code.strip().upper()).first()
    if not row:
        raise HTTPException(status_code=404, detail="Assessment not found")
    row.status = body.status
    db.commit()
    db.refresh(row)
    return to_result(row)
