"""SMS webhooks and the "send my ref code" endpoint. Mounted at /api/channels/sms."""

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.models import Assessment
from app.services.ratelimit import client_ip, sms_ip_limiter, sms_phone_limiter
from app.services.refcode import normalise_ref

from . import at_client, models
from .conversation import SMSConversation, find_patient
from .flows import sms_text
from .security import read_fields, require_webhook_secret

logger = logging.getLogger("endosignal.channels")
router = APIRouter()

class SendRequest(BaseModel):
    ref_code: str
    phone: str


def process_incoming(sender: str, text: str, message_id: str | None) -> None:
    """Runs after the webhook has already answered, with its own DB session."""
    try:
        models.init_channel_tables()
        db = models.SessionLocal()
        try:
            SMSConversation(db).handle(sender, text, message_id)
        finally:
            db.close()
    except Exception as exc:  # exception text can contain answers: log the type only
        logger.error("Inbound SMS from %s failed: %s",
                     at_client.mask_phone(sender), type(exc).__name__)


def send_ref_sms(phone: str, ref_code: str) -> None:
    """Use the patient's language if the phone is registered, else English."""
    lang = "en"
    try:
        models.init_channel_tables()
        db = models.SessionLocal()
        try:
            patient = find_patient(db, phone)
            lang = patient.lang if patient else "en"
        finally:
            db.close()
    except Exception as exc:
        logger.error("Language lookup failed: %s", type(exc).__name__)
    at_client.send_sms(phone, sms_text(lang, "ref_code", ref=ref_code))


@router.post("/incoming", dependencies=[Depends(require_webhook_secret)])
def incoming(background: BackgroundTasks, fields: dict = Depends(read_fields)) -> dict:
    sender = fields.get("from") or fields.get("phoneNumber") or ""
    background.add_task(process_incoming, sender, fields.get("text", ""), fields.get("id"))
    return {"status": "received"}


@router.post("/delivery", dependencies=[Depends(require_webhook_secret)])
def delivery(fields: dict = Depends(read_fields)) -> dict:
    logger.info(
        "Delivery report: status=%s reason=%s phone=%s",
        fields.get("status"), fields.get("failureReason"),
        at_client.mask_phone(fields.get("phoneNumber")),
    )
    return {"status": "received"}


@router.post("/send")
def send(
    body: SendRequest, request: Request, background: BackgroundTasks,
    db: Session = Depends(models.get_db),
) -> dict:
    """Called by the web results page. "queued" means accepted, not yet delivered.
    Rate-limited per IP and per phone; the ref code must exist."""
    sms_ip_limiter.check(client_ip(request))
    ref_code = normalise_ref(body.ref_code)
    if not ref_code:
        raise HTTPException(status_code=422, detail="Invalid reference code")
    phone = at_client.normalise_phone(body.phone)
    if not phone:
        raise HTTPException(status_code=422, detail="Invalid Kenyan phone number")
    sms_phone_limiter.check(phone)
    if not db.query(Assessment.id).filter(Assessment.ref_code == ref_code).first():
        raise HTTPException(status_code=404, detail="Assessment not found")
    background.add_task(send_ref_sms, phone, ref_code)
    return {"status": "queued"}
