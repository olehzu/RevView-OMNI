"""Replaceable UTC clock for Review Preparation."""

from datetime import UTC, datetime


def utc_now() -> datetime:
    return datetime.now(UTC)
