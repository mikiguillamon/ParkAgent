"""Pruebas reproducibles de ParkAgent."""

from datetime import UTC, datetime


def seed_clock():
    """Evaluate the dated municipal fixture just after its last retrieval."""
    return datetime(2026, 12, 12, 21, tzinfo=UTC)
