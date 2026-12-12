"""Clinician endpoints. Every route requires the X-Clinician-Key header.

Each clinician has a personal key "<key_id>.<secret>" (create_clinician.py). The shared
CLINICIAN_KEY still works, but only when DEMO_MODE=true. Every action is audited.
"""
import secrets
from dataclasses import dataclass
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import case, nullslast
from sqlalchemy.orm import Session

from app.channels.security import verify_pin
from app.config import settings
from app.db import get_db
from app.models import Assessment, AuditEvent, Clinician
from app.schemas import AssessmentResult, Status, StatusUpdate
from app.services.assessment import to_result
from app.services.refcode import normalise_ref


@dataclass
class ClinicianIdentity:
    id: Optional[int]  # None = the shared demo key
    name: str


def require_clinician(
    x_clinician_key: str | None = Header(default=None), db: Session = Depends(get_db)
) -> ClinicianIdentity:
    """401 for a missing, wrong or deactivated key (contract)."""
    key = (x_clinician_key or "").strip()
    if key and settings.DEMO_MODE and secrets.compare_digest(key.encode(), settings.CLINICIAN_KEY.encode()):
        return ClinicianIdentity(id=None, name="Demo key")
    key_id, _, secret = key.partition(".")
    if key_id and secret:
        row = db.query(Clinician).filter(Clinician.key_id == key_id, Clinician.active.is_(True)).first()
        if row and verify_pin(secret, row.key_hash):
            return ClinicianIdentity(id=row.id, name=row.name)
    raise HTTPException(status_code=401, detail="Invalid clinician key")


def audit(db: Session, who: ClinicianIdentity, action: str, ref_code: str | None = None) -> None:
    db.add(AuditEvent(clinician_id=who.id, action=action, ref_code=ref_code))
    db.commit()


router = APIRouter(dependencies=[Depends(require_clinician)])


def _find(db: Session, ref_code: str) -> Assessment:
    ref = normalise_ref(ref_code)
    row = db.query(Assessment).filter(Assessment.ref_code == ref).first() if ref else None
    if not row:
        raise HTTPException(status_code=404, detail="Assessment not found")
    return row


@router.get("/queue", response_model=list[AssessmentResult])
def get_queue(
    status: Status | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    who: ClinicianIdentity = Depends(require_clinician),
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
    results = [to_result(row) for row in q.all()]
    audit(db, who, "view_queue")
    return results


@router.get("/assessments/{ref_code}", response_model=AssessmentResult)
def get_case(ref_code: str, db: Session = Depends(get_db),
             who: ClinicianIdentity = Depends(require_clinician)):
    row = _find(db, ref_code)
    result = to_result(row)
    audit(db, who, "view_case", row.ref_code)
    return result


@router.patch("/assessments/{ref_code}", response_model=AssessmentResult)
def update_status(ref_code: str, body: StatusUpdate, db: Session = Depends(get_db),
                  who: ClinicianIdentity = Depends(require_clinician)):
    row = _find(db, ref_code)
    row.status = body.status
    db.add(AuditEvent(clinician_id=who.id, action="update_status", ref_code=row.ref_code))
    db.commit()
    db.refresh(row)
    return to_result(row)
