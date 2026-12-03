"""The in-memory Review Package store used by the v1.0.0 demo."""

from threading import Lock

from app.rev.models import AuditEvent, ReviewPackage


class ReviewPackageRepository:
    """Holds copies and inserts a package with its creation audit event atomically."""

    def __init__(self) -> None:
        self._packages: dict[str, ReviewPackage] = {}
        self._audit_events: list[AuditEvent] = []
        self._lock = Lock()

    def get(self, review_id: str) -> ReviewPackage | None:
        with self._lock:
            package = self._packages.get(review_id)
            return package.model_copy(deep=True) if package else None

    def save(self, package: ReviewPackage) -> None:
        with self._lock:
            self._packages[package.review_id] = package.model_copy(deep=True)

    def create(self, package: ReviewPackage, event: AuditEvent) -> bool:
        with self._lock:
            if package.review_id in self._packages:
                return False
            self._packages[package.review_id] = package.model_copy(deep=True)
            self._audit_events.append(event.model_copy(deep=True))
            return True

    def audit_events(self) -> list[AuditEvent]:
        with self._lock:
            return [event.model_copy(deep=True) for event in self._audit_events]
