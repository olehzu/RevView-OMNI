"""The in-memory Review Package store used by the v1.0.0 demo."""

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from threading import Lock

from app.ass.models import ReviewComment, SectionAssessment
from app.cls.closure_models import ClosureRecord
from app.rev.models import AuditEvent, Platform, ReviewPackage, ReviewPackageStatus

_AssessmentKey = tuple[str, Platform, str]
"""Review id, Platform, Reviewer identity (design/ass.md, Key decisions)."""
_CommentKey = tuple[str, str]
"""Review id, finding id."""


class AssessmentSave(StrEnum):
    """Represent the outcome of a version-checked Section Assessment write."""

    SAVED = "saved"
    NOT_OPEN = "not open"
    """The package is gone or no longer in the status assessment needs (PRE-2)."""
    STALE = "stale"


class CommentSave(StrEnum):
    """Represent the outcome of a version-checked finding update."""

    SAVED = "saved"
    NOT_OPEN = "not open"
    """The package is gone or no longer in the status findings need (PRE-1)."""
    STALE = "stale"
    """A newer version is stored, or no such finding is."""


class CommentCreate(StrEnum):
    """Represent the outcome of an attempt to record a new finding."""

    SAVED = "saved"
    NOT_OPEN = "not open"
    """The package is gone or no longer in the status findings need (PRE-1)."""
    DUPLICATE = "duplicate"
    """``matches`` named stored findings, so nothing was inserted (3a1)."""


@dataclass(frozen=True)
class CommentCreated:
    """Carry the creation outcome with the inserted finding or matching finding IDs."""

    outcome: CommentCreate
    comment: ReviewComment | None = None
    """The numbered finding, when ``outcome`` is SAVED."""
    duplicates: list[str] = field(default_factory=list)
    """The matching finding ids, when ``outcome`` is DUPLICATE."""


@dataclass(frozen=True)
class ClosureBegun:
    """What ``begin_closure`` found and did."""

    status: ReviewPackageStatus | None
    """The package's status when the checks ran; ``None`` when there is no package.
    Anything but "Closure pending" means nothing was saved."""
    record: ClosureRecord | None = None
    """The saved record, when the review moved to "Closure pending"."""


ClosureDecision = Callable[
    [ReviewPackage, list[SectionAssessment], list[ReviewComment]],
    tuple[ClosureRecord, AuditEvent],
]
"""Closure's checks over the stored package, assessments, and findings (ordered by
id). Returns the record and its Audit Event, or raises to refuse with nothing saved."""


class ReviewPackageRepository:
    """Holds copies and inserts each change with its audit event atomically."""

    def __init__(self) -> None:
        """Initialize isolated in-memory state and a lock for atomic operations."""
        self._packages: dict[str, ReviewPackage] = {}
        self._assessments: dict[_AssessmentKey, SectionAssessment] = {}
        self._comments: dict[_CommentKey, ReviewComment] = {}
        self._closures: dict[str, ClosureRecord] = {}
        self._audit_events: list[AuditEvent] = []
        self._lock = Lock()

    def get(self, review_id: str) -> ReviewPackage | None:
        """Return an isolated package snapshot, or None when the package is absent."""
        with self._lock:
            package = self._packages.get(review_id)
            return package.model_copy(deep=True) if package else None

    def save(self, package: ReviewPackage) -> None:
        """Replace the package snapshot with a deep copy."""
        with self._lock:
            self._packages[package.review_id] = package.model_copy(deep=True)

    def create(self, package: ReviewPackage, event: AuditEvent) -> bool:
        """Insert the package with its audit event, returning False on an ID collision."""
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

    def create_comment(
        self,
        draft: ReviewComment,
        make_event: Callable[[ReviewComment], AuditEvent],
        open_status: ReviewPackageStatus,
        matches: Callable[[list[ReviewComment]], list[str]] | None = None,
    ) -> CommentCreated:
        """Number a new finding and insert it and its event, or insert neither.

        Neither is inserted when the package is gone or not in ``open_status``, or
        when ``matches``, given the review's stored findings, names any of them (3a1).
        Every check, the number, and the write share one lock hold, so two findings
        recorded at once never share an id, are never refused as stale, and cannot
        both pass the duplicate check. ``draft``'s id and version are ignored;
        ``make_event`` gets the numbered finding so the event can name it.
        """
        with self._lock:
            package = self._packages.get(draft.review_id)
            if package is None or package.status != open_status:
                return CommentCreated(CommentCreate.NOT_OPEN)
            stored = [
                c for c in self._comments.values() if c.review_id == draft.review_id
            ]
            duplicates = matches(stored) if matches else []
            if duplicates:
                return CommentCreated(CommentCreate.DUPLICATE, duplicates=duplicates)
            numbers = [c.number for c in stored]
            comment = draft.model_copy(
                update={"finding_id": f"F-{max(numbers, default=0) + 1}", "version": 1},
                deep=True,
            )
            event = make_event(comment)
            self._comments[(comment.review_id, comment.finding_id)] = comment
            self._audit_events.append(event.model_copy(deep=True))
            return CommentCreated(CommentCreate.SAVED, comment.model_copy(deep=True))

    def save_comment(
        self,
        comment: ReviewComment,
        event: AuditEvent,
        expected_version: int,
        open_status: ReviewPackageStatus,
    ) -> CommentSave:
        """Replace a stored finding and insert its event, or neither.

        As ``save_assessment``: the status and version checks run in the same lock
        hold as the write. Only an edit or an Author Response comes here; a new
        finding goes through ``create_comment``.
        """
        key = (comment.review_id, comment.finding_id)
        with self._lock:
            package = self._packages.get(comment.review_id)
            if package is None or package.status != open_status:
                return CommentSave.NOT_OPEN
            stored = self._comments.get(key)
            if stored is None or stored.version != expected_version:
                return CommentSave.STALE
            self._comments[key] = comment.model_copy(deep=True)
            self._audit_events.append(event.model_copy(deep=True))
            return CommentSave.SAVED

    def begin_closure(self, review_id: str, decide: ClosureDecision) -> ClosureBegun:
        """Steps 2-3 of UC-CLS-close-review in one lock hold (design/cls.md,
        Implementation rules).

        Only a "Notified" package is checked. ``decide`` sees the assessments and
        findings as stored at that moment; if it returns, the record, the status
        "Closure pending", and the event are saved together. Because assessment and
        finding writes re-check "Notified" under this lock, none lands after the
        freeze. If ``decide`` raises, nothing is saved.
        """
        with self._lock:
            package = self._packages.get(review_id)
            if package is None:
                return ClosureBegun(None)
            if package.status != ReviewPackageStatus.NOTIFIED:
                return ClosureBegun(package.status)
            assessments = [
                a.model_copy(deep=True)
                for a in self._assessments.values()
                if a.review_id == review_id
            ]
            comments = sorted(
                (
                    c.model_copy(deep=True)
                    for c in self._comments.values()
                    if c.review_id == review_id
                ),
                key=lambda c: c.number,
            )
            record, event = decide(package.model_copy(deep=True), assessments, comments)
            pending = ReviewPackageStatus.CLOSURE_PENDING
            record = record.model_copy(update={"status": pending}, deep=True)
            self._closures[review_id] = record
            self._packages[review_id] = package.model_copy(update={"status": pending})
            self._audit_events.append(event.model_copy(deep=True))
            return ClosureBegun(pending, record.model_copy(deep=True))

    def finish_closure(self, record: ClosureRecord, event: AuditEvent) -> bool:
        """Step 5: save the commit's details, the status "Closed", and the event
        together, only while the review is still "Closure pending"; else nothing."""
        with self._lock:
            package = self._packages.get(record.review_id)
            if package is None or package.status != ReviewPackageStatus.CLOSURE_PENDING:
                return False
            closed = ReviewPackageStatus.CLOSED
            self._closures[record.review_id] = record.model_copy(
                update={"status": closed}, deep=True
            )
            self._packages[record.review_id] = package.model_copy(
                update={"status": closed}
            )
            self._audit_events.append(event.model_copy(deep=True))
            return True

    def closure(self, review_id: str) -> ClosureRecord | None:
        """The review's ClosureRecord, pending or closed; ``None`` if never begun."""
        with self._lock:
            record = self._closures.get(review_id)
            return record.model_copy(deep=True) if record else None

    def audit_events(self) -> list[AuditEvent]:
        """Return copies of the stored audit events in insertion order."""
        with self._lock:
            return [event.model_copy(deep=True) for event in self._audit_events]
