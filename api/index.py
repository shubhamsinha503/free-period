"""Vercel entry point: Vercel runs this FastAPI app as a Python function. Docker uses app.main directly."""
from app.main import app  # noqa: F401
