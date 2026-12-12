"""Reference codes: "ES-" + 8 chars from an unambiguous alphabet, shown as ES-XXXX-XXXX.

32^8 (about 1.1 trillion) codes, so they cannot be enumerated through the public
lookup endpoints. Old rows keep their 4-character codes (ES-XXXX), which are still
accepted everywhere.
"""
import re
import secrets
from typing import Optional

from sqlalchemy.orm import Session

from app.models import Assessment

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
# Optional dashes, so "ES-ABCD-EFGH", "ES-ABCDEFGH" and "ESABCDEFGH" are the same code.
_PATTERN = re.compile(rf"ES-?([{ALPHABET}]{{4}})(?:-?([{ALPHABET}]{{4}}))?")


def normalise_ref(raw: object) -> Optional[str]:
    """Canonical form (ES-XXXX-XXXX, or legacy ES-XXXX), or None if it is not a ref code."""
    text = re.sub(r"\s+", "", str(raw or "")).upper()
    match = _PATTERN.fullmatch(text)
    if not match:
        return None
    first, second = match.groups()
    return f"ES-{first}-{second}" if second else f"ES-{first}"


def _generate() -> str:
    # secrets, not random: the code is the only key to a patient's result page.
    chars = "".join(secrets.choice(ALPHABET) for _ in range(8))
    return f"ES-{chars[:4]}-{chars[4:]}"


def unique_ref_code(db: Session) -> str:
    for _ in range(20):
        code = _generate()
        if not db.query(Assessment.id).filter(Assessment.ref_code == code).first():
            return code
    raise RuntimeError("Could not generate a unique ref code")
