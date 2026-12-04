"""Serve the built page and existing API together for the synthetic hosted demo."""

from pathlib import Path

from fastapi.staticfiles import StaticFiles

from app.main import app

# API routes are registered first. Mount only the built public assets, never SVN.
assets = Path(__file__).resolve().parents[1] / "frontend" / "dist"
app.mount("/", StaticFiles(directory=assets, html=True), name="frontend")
