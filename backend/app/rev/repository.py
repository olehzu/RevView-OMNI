"""Review Package persistence boundaries.

The application repository is PostgreSQL-backed.
The in-memory implementation remains available only for isolated unit tests.
"""

import json
import os
from datetime import UTC, datetime
from threading import Lock
from typing import Any, Protocol

from app.rev.models import AuditEvent, ReviewPackage


class ReviewPackageStore(Protocol):
    def get(self, review_id: str) -> ReviewPackage | None: ...
    def list(self) -> list[ReviewPackage]: ...
    def save(self, package: ReviewPackage) -> None: ...
    def save_with_audit(self, package: ReviewPackage, event: AuditEvent) -> None: ...
    def record_audit_event(self, review_id: str, event: AuditEvent) -> None: ...


class ReviewPackageRepository:
    """In-memory store used only when tests explicitly inject it."""

    def __init__(self) -> None:
        self._packages: dict[str, ReviewPackage] = {}
        self._lock = Lock()

    def get(self, review_id: str) -> ReviewPackage | None:
        with self._lock:
            package = self._packages.get(review_id)
            return package.model_copy(deep=True) if package else None

    def list(self) -> list[ReviewPackage]:
        with self._lock:
            return [
                package.model_copy(deep=True)
                for package in sorted(self._packages.values(), key=lambda item: item.review_id)
            ]

    def save(self, package: ReviewPackage) -> None:
        with self._lock:
            self._packages[package.review_id] = package.model_copy(deep=True)

    def save_with_audit(self, package: ReviewPackage, event: AuditEvent) -> None:
        with self._lock:
            copy = package.model_copy(deep=True)
            copy.audit_events.append(event)
            self._packages[copy.review_id] = copy

    def record_audit_event(self, review_id: str, event: AuditEvent) -> None:
        with self._lock:
            package = self._packages.get(review_id)
            if package is not None:
                package.audit_events.append(event)


class PostgresReviewPackageRepository:
    """PostgreSQL repository for all durable Review Package state."""

    def __init__(self, database_url: str | None = None) -> None:
        url = database_url or os.environ.get("REVVIEW_DATABASE_URL")
        if not url:
            raise RuntimeError("REVVIEW_DATABASE_URL is required for PostgreSQL storage")
        try:
            import psycopg  # type: ignore[import-not-found]
            from psycopg.rows import tuple_row  # type: ignore[import-not-found]
        except ImportError as error:
            raise RuntimeError(
                "The PostgreSQL driver is not installed. Install the backend dependencies."
            ) from error
        self._connection = psycopg.connect(url, row_factory=tuple_row)
        self._lock = Lock()
        self._initialize()

    def _initialize(self) -> None:
        with self._connection.transaction(), self._connection.cursor() as cursor:
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS review_packages (
                        review_id TEXT PRIMARY KEY,
                        payload JSONB NOT NULL,
                        updated_at TIMESTAMPTZ NOT NULL
                    )
                    """
                )
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS audit_events (
                        event_id TEXT PRIMARY KEY,
                        review_id TEXT NOT NULL REFERENCES review_packages(review_id),
                        action TEXT NOT NULL,
                        actor TEXT NOT NULL,
                        occurred_at TIMESTAMPTZ NOT NULL,
                        details JSONB NOT NULL
                    )
                    """
                )

    def get(self, review_id: str) -> ReviewPackage | None:
        with self._lock, self._connection.cursor() as cursor:
                cursor.execute("SELECT payload FROM review_packages WHERE review_id = %s", (review_id,))
                row = cursor.fetchone()
        return ReviewPackage.model_validate(row[0]) if row else None

    def list(self) -> list[ReviewPackage]:
        with self._lock, self._connection.cursor() as cursor:
            cursor.execute("SELECT payload FROM review_packages ORDER BY review_id")
            rows = cursor.fetchall()
        return [ReviewPackage.model_validate(row[0]) for row in rows]

    def save(self, package: ReviewPackage) -> None:
        with self._lock, self._connection.transaction(), self._connection.cursor() as cursor:
                self._upsert_package(cursor, package)

    def save_with_audit(self, package: ReviewPackage, event: AuditEvent) -> None:
        copy = package.model_copy(deep=True)
        copy.audit_events.append(event)
        with self._lock, self._connection.transaction(), self._connection.cursor() as cursor:
                self._upsert_package(cursor, copy)
                self._insert_audit(cursor, copy.review_id, event)

    def record_audit_event(self, review_id: str, event: AuditEvent) -> None:
        package = self.get(review_id)
        if package is None:
            return
        package.audit_events.append(event)
        with self._lock, self._connection.transaction(), self._connection.cursor() as cursor:
                self._upsert_package(cursor, package)
                self._insert_audit(cursor, review_id, event)

    @staticmethod
    def _upsert_package(cursor: Any, package: ReviewPackage) -> None:
        cursor.execute(
            """
            INSERT INTO review_packages(review_id, payload, updated_at)
            VALUES (%s, %s::jsonb, %s)
            ON CONFLICT(review_id) DO UPDATE SET payload = EXCLUDED.payload, updated_at = EXCLUDED.updated_at
            """,
            (package.review_id, json.dumps(package.model_dump(mode="json")), datetime.now(UTC)),
        )

    @staticmethod
    def _insert_audit(cursor: Any, review_id: str, event: AuditEvent) -> None:
        cursor.execute(
            """
            INSERT INTO audit_events(event_id, review_id, action, actor, occurred_at, details)
            VALUES (%s, %s, %s, %s, %s, %s::jsonb)
            ON CONFLICT(event_id) DO NOTHING
            """,
            (event.id, review_id, event.action, event.actor, event.occurred_at, json.dumps(event.details)),
        )

    def close(self) -> None:
        self._connection.close()
