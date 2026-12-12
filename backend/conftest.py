"""Test environment, set before any test module imports app.config.

pytest loads this root conftest before collecting app/channels/tests and tests/,
so the settings singleton always sees these values whatever the collection order.
"""
import os
import tempfile

import pytest

_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp.name}"
os.environ["CLINICIAN_KEY"] = "test-key"
os.environ["DEMO_MODE"] = "true"  # the shared key is accepted only in demo mode
os.environ["TRUSTED_PROXY_HOPS"] = "0"


@pytest.fixture(autouse=True)
def _fresh_rate_limits():
    from app.services import ratelimit

    ratelimit.reset_all()
    yield
    ratelimit.reset_all()
