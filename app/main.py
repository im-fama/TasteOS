"""Entry point kept from the repo skeleton: `from app.main import app` and `uvicorn app.main:app`.

The application lives in app/backend/tasteos_api (FastAPI, see app/README.md).
"""

import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parent / "backend"
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from tasteos_api.main import app  # noqa: E402

__all__ = ["app"]
