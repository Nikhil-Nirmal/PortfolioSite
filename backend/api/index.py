"""Vercel entry point.

Vercel serves each file in api/ as a function; vercel.json rewrites every path to
this one, and the FastAPI app does its own routing from there. The sys.path line
makes the `app` package importable however the runtime sets the working directory.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import app  # noqa: E402,F401
