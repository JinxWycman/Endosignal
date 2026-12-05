"""Unique reference codes: "ES-" + 4 chars from an unambiguous alphabet."""
import secrets

from sqlalchemy.orm import Session

from app.models import Assessment

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _generate() -> str:
    # secrets, not random: the code is the only key to a patient's result page.
    return "ES-" + "".join(secrets.choice(ALPHABET) for _ in range(4))


def unique_ref_code(db: Session) -> str:
    for _ in range(20):
        code = _generate()
        if not db.query(Assessment.id).filter(Assessment.ref_code == code).first():
            return code
    raise RuntimeError("Could not generate a unique ref code")
