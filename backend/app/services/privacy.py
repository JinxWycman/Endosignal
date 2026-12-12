"""Patient data rights: delete one check, or forget a USSD patient."""
from sqlalchemy.orm import Session

from app.channels import models as channel_models
from app.channels.models import EndoPatient, EndoPinAttempt, EndoSmsSession
from app.models import Assessment


def delete_assessment(db: Session, row: Assessment) -> None:
    """Remove one check completely, including its copy in the SMS session data."""
    if row.phone:
        channel_models.init_channel_tables()
        sessions = db.query(EndoSmsSession).filter(EndoSmsSession.phone == row.phone).all()
        for session in sessions:
            if (session.data or {}).get("ref_code") == row.ref_code:
                session.data = {"deleted": True}  # new dict: JSON edits in place are not tracked
        patient = db.query(EndoPatient).filter(EndoPatient.phone == row.phone).first()
        if patient and patient.last_ref_code == row.ref_code:
            patient.last_ref_code = None
    db.delete(row)
    db.commit()


def forget_patient(db: Session, phone: str) -> None:
    """USSD "Delete my data": remove the registration, PIN, SMS sessions and lockout row,
    and the phone number on past checks. The checks stay, anonymised, for statistics."""
    channel_models.init_channel_tables()
    db.query(EndoSmsSession).filter(EndoSmsSession.phone == phone).delete(synchronize_session=False)
    db.query(EndoPinAttempt).filter(EndoPinAttempt.phone == phone).delete(synchronize_session=False)
    db.query(EndoPatient).filter(EndoPatient.phone == phone).delete(synchronize_session=False)
    db.query(Assessment).filter(Assessment.phone == phone).update(
        {Assessment.phone: None}, synchronize_session=False
    )
    db.commit()
