"""In-memory, per-process sliding-window rate limits.

The state lives in this process only, so the backend must run a single worker
(render.yaml does). With several workers each would allow the full limit.
"""
import math
import threading
import time
from collections import deque

from fastapi import HTTPException, Request

from app.config import settings

_registry: list["RateLimiter"] = []


class RateLimiter:
    def __init__(self, name: str, limit: int, window_seconds: float) -> None:
        self.name, self.limit, self.window = name, limit, window_seconds
        self._hits: dict[str, deque] = {}
        self._lock = threading.Lock()
        _registry.append(self)

    def hit(self, key: str) -> float:
        """Count one request; return 0 if allowed, else seconds until the next is allowed."""
        now = time.monotonic()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] >= self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return self.window - (now - hits[0])
            hits.append(now)
            if len(self._hits) > 10_000:  # bound memory: drop idle keys
                self._hits = {k: v for k, v in self._hits.items() if v and now - v[-1] < self.window}
            return 0.0

    def check(self, key: str) -> None:
        """Raise the contract 429 {"detail": ...} when the limit is reached."""
        wait = self.hit(key)
        if wait:
            raise HTTPException(
                status_code=429,
                detail="Too many requests. Please wait a moment and try again.",
                headers={"Retry-After": str(max(1, math.ceil(wait)))},
            )

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


def reset_all() -> None:
    """For tests."""
    for limiter in _registry:
        limiter.reset()


def client_ip(request: Request) -> str:
    """The caller's IP. Behind a proxy, X-Forwarded-For entries are counted from the right:
    TRUSTED_PROXY_HOPS=1 trusts the one entry our own proxy (Render) appended. The
    left-hand entries are sent by the client and can be forged, so they are never used."""
    hops = settings.TRUSTED_PROXY_HOPS
    forwarded = request.headers.get("x-forwarded-for", "")
    if hops > 0 and forwarded:
        parts = [p.strip() for p in forwarded.split(",") if p.strip()]
        if len(parts) >= hops:
            return parts[-hops]
    return request.client.host if request.client else "unknown"


# Limits (per client IP unless noted).
lookup_limiter = RateLimiter("lookup", 30, 60)        # GET /assessments/{ref}, report.pdf, DELETE
create_limiter = RateLimiter("create", 10, 60)        # POST /assessments
sms_ip_limiter = RateLimiter("sms_ip", 5, 60)         # POST /channels/sms/send, per IP
sms_phone_limiter = RateLimiter("sms_phone", 3, 3600)  # POST /channels/sms/send, per phone


def limit(limiter: RateLimiter):
    """FastAPI dependency: rate-limit a route by client IP."""
    def dependency(request: Request) -> None:
        limiter.check(client_ip(request))
    return dependency
