import os
import sys
import tempfile
from pathlib import Path

import pytest

# تنظیمات باید پیش از import شدن اپلیکیشن اعمال شوند.
_TMP_DIR = Path(tempfile.mkdtemp(prefix="pps-tests-"))
os.environ.setdefault("DATABASE_URL", f"sqlite+pysqlite:///{_TMP_DIR / 'test.db'}")
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DEMO_MODE", "true")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture()
def client() -> TestClient:
    return TestClient(app)
