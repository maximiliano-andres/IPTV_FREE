"""Punto de entrada compatible con `uv run uvicorn main:app --reload`."""

from backend.app import app, create_app

__all__ = ["app", "create_app"]
