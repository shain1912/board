"""Vercel entrypoint: exposes the FastAPI `app` from the src/ package."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from board_api.api import app  # noqa: E402,F401
