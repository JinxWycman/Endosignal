"""ENDOSIGNAL FastAPI app: routers, CORS, startup and channel plug-ins."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.db import engine
from app.models import Base
from app.routers import clinician, public

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("endosignal")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    # Load the model up front so the first request is fast; never block startup.
    from app.services import ml

    if ml.is_available():
        logger.info("ML model loaded (%d features).", len(ml._features))
    else:
        logger.warning("ML model not loaded: run `python train.py` in backend/.")
    yield


app = FastAPI(title="ENDOSIGNAL API", version="1.0.0", lifespan=lifespan)

# Contract: CORS from the local frontend only, plus the deployed frontend if set.
origins = ["http://localhost:3000", "http://127.0.0.1:3000"]
if settings.FRONTEND_URL:
    origins.append(settings.FRONTEND_URL.rstrip("/"))
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Clinician-Key"],
)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Contract error shape is {"detail": "message"}: flatten Pydantic's list."""
    messages = []
    for err in exc.errors():
        field = ".".join(str(part) for part in err.get("loc", []) if part not in ("body", "query", "path"))
        messages.append(f"{field}: {err.get('msg')}" if field else str(err.get("msg")))
    return JSONResponse(status_code=422, content={"detail": "; ".join(messages) or "Invalid request"})


app.include_router(public.router, prefix="/api")
app.include_router(clinician.router, prefix="/api/clinician")

# Channel plug-ins, owned by the USSD/SMS developer. A broken or missing channel
# must never stop the app starting.
ussd_loaded = sms_loaded = False
if settings.USSD_ENABLED:
    try:
        from app.channels.ussd import router as ussd_router

        app.include_router(ussd_router, prefix="/api/channels/ussd")
        ussd_loaded = True
        logger.info("USSD channel router loaded.")
    except Exception as exc:
        logger.warning("USSD channel router not loaded: %s", exc)

if settings.SMS_ENABLED:
    try:
        from app.channels.sms import router as sms_router

        app.include_router(sms_router, prefix="/api/channels/sms")
        sms_loaded = True
        logger.info("SMS channel router loaded.")
    except Exception as exc:
        logger.warning("SMS channel router not loaded: %s", exc)

# /api/config reports a channel only if its flag is on AND its router loaded.
public.set_config_flags(sms=sms_loaded, ussd=ussd_loaded)
