"""Create a clinician account and print its personal key ONCE.

Run from backend/:
    python create_clinician.py "Dr Jane Doe" --facility "Demo County Hospital A"
    python create_clinician.py --deactivate 3

Only a PBKDF2 hash of the key is stored: if it is lost, create a new account.
"""
import argparse
import secrets
import sys

from app.channels.security import hash_pin
from app.db import SessionLocal, engine
from app.models import Base, Clinician


def create(name: str, facility: str | None) -> tuple[int, str]:
    Base.metadata.create_all(bind=engine)
    key_id = secrets.token_hex(4)
    secret = secrets.token_urlsafe(24)
    with SessionLocal() as db:
        row = Clinician(name=name, facility=facility, key_id=key_id, key_hash=hash_pin(secret))
        db.add(row)
        db.commit()
        return row.id, f"{key_id}.{secret}"


def deactivate(clinician_id: int) -> bool:
    with SessionLocal() as db:
        row = db.get(Clinician, clinician_id)
        if not row:
            return False
        row.active = False
        db.commit()
        return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("name", nargs="?", help="clinician's name")
    parser.add_argument("--facility", help="facility (optional)")
    parser.add_argument("--deactivate", type=int, metavar="ID", help="deactivate a clinician by id")
    args = parser.parse_args()
    if args.deactivate is not None:
        ok = deactivate(args.deactivate)
        print("Deactivated." if ok else "No clinician with that id.")
        return 0 if ok else 1
    if not args.name or not args.name.strip():
        parser.error("name is required")
    clinician_id, key = create(args.name.strip(), (args.facility or "").strip() or None)
    print(f"Created clinician {clinician_id}.")
    print(f"Personal key (shown once, store it safely): {key}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
