"""Test environment, set before any test module imports app.config.

pytest loads this root conftest before collecting app/channels/tests and tests/,
so the settings singleton always sees these values whatever the collection order.
"""
import os
import tempfile

_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp.name}"
os.environ["CLINICIAN_KEY"] = "test-key"
