"""The in-memory Review Package store used by the v1.0.0 demo."""

from enum import StrEnum
from threading import Lock

from app.ass.models import ReviewComment, SectionAssessment
from app.rev.models import AuditEvent, Platform, ReviewPackage, ReviewPackageStatus

_AssessmentKey = tuple[str, Platform, str]
"""Review id, Platform, Reviewer identity (design/ass.md, Key decisions)."""
_CommentKey = tuple[str, str]
"""Review id, finding id."""


class AssessmentSave(StrEnum):
    SAVED = "saved"
    NOT_OPEN = "not open"
    """The package is gone or no longer in the status assessment needs (PRE-2)."""
    STALE = "stale"


class CommentSave(StrEnum):
    SAVED = "saved"
    NOT_OPEN = "not open"
    """The package is gone or no longer in the status findings need (PRE-1)."""
    STALE = "stale"
    """A newer version is stored, or, for a new finding, its id is already taken."""


class ReviewPackageRepository:
    """Holds copies and inserts each change with its audit event atomically."""

    def __init__(self) -> None:
        self._packages: dict[str, ReviewPackage] = {}
        self._assessments: dict[_AssessmentKey, SectionAssessment] = {}
        self._comments: dict[_CommentKey, ReviewComment] = {}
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

    def assessments(self, review_id: str) -> list[SectionAssessment]:
        """Every Reviewer's Section Assessments for the review, first saved first."""
        with self._lock:
            return [
                a.model_copy(deep=True)
                for a in self._assessments.values()
                if a.review_id == review_id
            ]

    def save_assessment(
        self,
        assessment: SectionAssessment,
        event: AuditEvent,
        expected_version: int,
        open_status: ReviewPackageStatus,
    ) -> "AssessmentSave":
        """Replace the Reviewer's assessment and insert its event, or neither.

        Both checks run in the same lock hold as the write, so no assessment is saved
        after the package leaves ``open_status`` (closure's freeze, design/cls.md) or
        over a newer version; ``0`` means none is stored yet (section 8.2.8).
        """
        key = (assessment.review_id, assessment.platform, assessment.reviewer_identity)
        with self._lock:
            package = self._packages.get(assessment.review_id)
            if package is None or package.status != open_status:
                return AssessmentSave.NOT_OPEN
            stored = self._assessments.get(key)
            if (stored.version if stored else 0) != expected_version:
                return AssessmentSave.STALE
            self._assessments[key] = assessment.model_copy(deep=True)
            self._audit_events.append(event.model_copy(deep=True))
            return AssessmentSave.SAVED

    def comments(self, review_id: str) -> list[ReviewComment]:
        """The review's findings, ordered by id (``F-1``, ``F-2``, …)."""
        with self._lock:
            found = [
                c.model_copy(deep=True)
                for c in self._comments.values()
                if c.review_id == review_id
            ]
        return sorted(found, key=lambda c: c.number)

    def save_comment(
        self,
        comment: ReviewComment,
        event: AuditEvent,
        expected_version: int,
        open_status: ReviewPackageStatus,
    ) -> CommentSave:
        """Insert or replace the finding and insert its event, or neither.

        As ``save_assessment``: the status and version checks run in the same lock
        hold as the write. ``0`` means a new finding, refused if its id is taken.
        """
        key = (comment.review_id, comment.finding_id)
        with self._lock:
            package = self._packages.get(comment.review_id)
            if package is None or package.status != open_status:
                return CommentSave.NOT_OPEN
            stored = self._comments.get(key)
            if (stored.version if stored else 0) != expected_version:
                return CommentSave.STALE
            self._comments[key] = comment.model_copy(deep=True)
            self._audit_events.append(event.model_copy(deep=True))
            return CommentSave.SAVED

    def audit_events(self) -> list[AuditEvent]:
        with self._lock:
            return [event.model_copy(deep=True) for event in self._audit_events]
