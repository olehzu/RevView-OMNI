"""UC-CLS-close-review: steps 1-5 with 2a, 3a, and 4a (design/cls.md).

From "Notified", the checks (export's data, fresh state, 2a, 3a) and the freeze to
"Closure pending" happen in one store lock hold. The documents are then generated and
committed through Export, and the review is marked "Closed" inside Export's commit
lock, so two retries give one commit. Every failure after the freeze leaves the review
"Closure pending" (4a1); a retry repeats only steps 4-5 from the stored record (4a2).
"""

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime

from app.ass.assessment import Grid, _tabs, _text
from app.ass.criteria import ChecklistCriteria
from app.ass.models import (
    FINAL_RESULTS,
    FOLLOW_UP_RESOLUTIONS,
    ResolutionStatus,
    ReviewComment,
    SectionAssessment,
)
from app.cls.closure_models import (
    ClosureContent,
    ClosureRecord,
    FinalStatus,
    FindingEntry,
    FindingSummary,
)
from app.cls.errors import (
    ClosureInvalid,
    ClosureNotFound,
    ClosureOutcomeFixed,
    ClosureSectionsIncomplete,
    ClosureStale,
    ReviewNotClosable,
)
from app.cls.export import ExportResult, ExportService, _check_complete
from app.errors import AppError
from app.integration.common import IntegrationRefused, IntegrationUnavailable
from app.rev.assembly import ReviewPackageNotFound
from app.rev.models import AuditEvent, Platform, ReviewPackage, ReviewPackageStatus
from app.rev.repository import ReviewPackageRepository

logger = logging.getLogger(__name__)

CLOSURE_PENDING = "closure pending"
REVIEW_CLOSED = "review closed"


@dataclass(frozen=True)
class SeenSection:
    """One saved assessment as the closer's page showed it."""

    platform: str
    reviewer_identity: str
    state: str


@dataclass(frozen=True)
class Seen:
    """What the closer's page showed (design/cls.md, Closure checks, section 8.2.8)."""

    findings: frozenset[tuple[str, int]] = frozenset()
    """Each finding as ``(finding_id, version)``."""
    sections: frozenset[SeenSection] = frozenset()


@dataclass(frozen=True)
class CloseRequest:
    """The request body; all of it is absent for a plain retry."""

    final_status: str | None = None
    disposition: str | None = None
    seen: Seen = field(default_factory=Seen)

    @property
    def names_an_outcome(self) -> bool:
        """Whether the body names an outcome, which a retry must match."""
        return self.final_status is not None or self.disposition is not None


def _event(
    review_id: str, actor: str, action: str, result: str, at: datetime
) -> AuditEvent:
    """An Audit Event with no text beyond the result (section 8.2.9)."""
    return AuditEvent(
        event_id=f"evt-{uuid.uuid4()}",
        actor_identity=actor,
        action=action,
        review_id=review_id,
        result=result,
        occurred_at_utc=at,
    )


def _blocking(
    package: ReviewPackage,
    assessments: list[SectionAssessment],
    grids: dict[Platform, Grid],
) -> list[str]:
    """2a: each section without exactly one Reviewer's resolved assessment."""
    blocking = []
    for tab in _tabs(package):
        saved = [a for a in assessments if a.platform == tab.platform]
        name = tab.platform.value
        if not saved:
            blocking.append(f"{name}: unassessed")
        elif len(saved) > 1:  # until OI-67 settles sign-off for several Reviewers
            blocking.append(f"{name}: assessed by several Reviewers")
        else:
            state = grids[tab.platform].state(saved[0])
            if state.value not in {r.value for r in FINAL_RESULTS}:
                blocking.append(f"{name}: {state.value}")
    return blocking


def _final_status(value: str | None) -> FinalStatus:
    """Parse the closer's final status or refuse it (3a)."""
    allowed = ", ".join(s.value for s in FinalStatus)
    if value is None:
        raise ClosureInvalid(f"A final status is required: one of {allowed}.")
    try:
        return FinalStatus(value)
    except ValueError:
        raise ClosureInvalid(
            f'The final status "{value}" is not one of {allowed}.'
        ) from None


def _summary(comments: list[ReviewComment]) -> FindingSummary:
    """3a1: every finding with its status, and the count in each status."""
    return FindingSummary(
        counts={
            status: sum(c.resolution_status == status for c in comments)
            for status in ResolutionStatus
        },
        findings=[
            FindingEntry(
                finding_id=c.finding_id,
                platform=c.platform,
                resolution_status=c.resolution_status,
                author_position=c.author_position,
            )
            for c in comments
        ],
    )


class ClosureService:
    """Close a "Notified" review and retain its evidence in SVN."""

    def __init__(
        self,
        repository: ReviewPackageRepository,
        export: ExportService,
        criteria: ChecklistCriteria,
        clock: Callable[[], datetime],
    ) -> None:
        """Use the store, Export's generation and commit, the template's Checklist
        Items, and the replaceable clock (section 8.2.2)."""
        self._repository = repository
        self._export = export
        self._criteria = criteria
        self._clock = clock

    def close(
        self, review_id: str, closer: str, request: CloseRequest
    ) -> ClosureRecord:
        """Close the review, or retry retaining its evidence.

        Args:
            review_id: A "Notified" review, or a "Closure pending" one to retry.
            closer: The person making this attempt.
            request: The outcome and what the page showed; empty for a retry.

        Returns:
            The ClosureRecord with status "Closed", only after SVN confirms the commit.

        Raises:
            AppError: The review cannot be closed, or a step 4 failure (4a).
            IntegrationUnavailable: SVN did not answer (4a).
            IntegrationRefused: SVN refused the commit (4a).
        """
        try:
            record = self._close(review_id, closer, request)
        except IntegrationUnavailable as exc:
            _log(review_id, "refused", f"{exc.source.upper()}_UNAVAILABLE", None)
            raise
        except IntegrationRefused as exc:
            _log(review_id, "refused", f"{exc.source.upper()}_COMMIT_FAILED", None)
            raise
        except AppError as exc:
            _log(review_id, "refused", exc.code, None)
            raise
        _log(review_id, "closed", None, record.revision)
        return record

    def get(self, review_id: str) -> ClosureRecord:
        """The review's ClosureRecord, pending or closed."""
        if self._repository.get(review_id) is None:
            raise ReviewPackageNotFound()
        record = self._repository.closure(review_id)
        if record is None:
            raise ClosureNotFound()
        return record

    def _close(
        self, review_id: str, closer: str, request: CloseRequest
    ) -> ClosureRecord:
        """Freeze from "Notified" (steps 2-3), or take the stored outcome to retry;
        then retain the evidence (steps 4-5)."""
        package = self._repository.get(review_id)
        if package is None:
            raise ReviewPackageNotFound()
        record: ClosureRecord | None = None
        if package.status == ReviewPackageStatus.NOTIFIED:
            record = self._begin(review_id, package, closer, request)
        elif package.status != ReviewPackageStatus.CLOSURE_PENDING:
            raise ReviewNotClosable(package.status)
        if record is None:  # a retry, or another closer froze it first
            record = self._stored_outcome(review_id, request)
        return self._retain(review_id, closer, record)

    def _begin(
        self,
        review_id: str,
        package: ReviewPackage,
        closer: str,
        request: CloseRequest,
    ) -> ClosureRecord | None:
        """Steps 2-3 under one store lock hold; ``None`` when it was already frozen."""
        # Read before the lock, so no template I/O happens while it is held.
        grids = {
            tab.platform: Grid(
                paths=list(tab.changed_files),
                items=self._criteria.items(tab.platform),
            )
            for tab in _tabs(package)
        }
        requested_at = self._clock()
        if requested_at.tzinfo is None:
            raise ValueError("The Review Closure clock must return an aware time.")

        def decide(
            stored: ReviewPackage,
            assessments: list[SectionAssessment],
            comments: list[ReviewComment],
        ) -> tuple[ClosureRecord, AuditEvent]:
            """Checks and computing only: it runs inside the store lock."""
            _check_complete(stored)  # export's data checks first (EXPORT_INCOMPLETE)
            if _tabs(stored) != _tabs(package):
                raise ClosureStale()  # the sections changed after the items were read
            shown_sections = {
                SeenSection(a.platform.value, a.reviewer_identity, state.value)
                for a in assessments
                if (grid := grids.get(a.platform)) is not None
                for state in [grid.state(a)]
            }
            shown_findings = {(c.finding_id, c.version) for c in comments}
            if (
                shown_sections != request.seen.sections
                or shown_findings != request.seen.findings
            ):
                raise ClosureStale()
            if not grids:
                raise ClosureSectionsIncomplete(["no Review Sections"])
            blocking = _blocking(stored, assessments, grids)
            if blocking:
                raise ClosureSectionsIncomplete(blocking)
            final_status = _final_status(request.final_status)
            disposition = _text(request.disposition)
            unresolved = [
                c.finding_id
                for c in comments
                if c.resolution_status in FOLLOW_UP_RESOLUTIONS
            ]
            if unresolved and final_status == FinalStatus.PASS:
                raise ClosureInvalid(
                    f"The final status cannot be pass while {', '.join(unresolved)} "
                    "is unresolved."
                )
            if unresolved and disposition is None:
                raise ClosureInvalid(
                    f"A disposition is required while {', '.join(unresolved)} "
                    "is unresolved."
                )
            record = ClosureRecord(
                review_id=review_id,
                status=ReviewPackageStatus.CLOSURE_PENDING,
                final_status=final_status,
                disposition=disposition,
                findings_summary=_summary(comments),
                closed_by=closer,
                requested_at_utc=requested_at,
            )
            event = _event(
                review_id, closer, CLOSURE_PENDING, final_status.value, requested_at
            )
            return record, event

        begun = self._repository.begin_closure(review_id, decide)
        if begun.status is None:
            raise ReviewPackageNotFound()
        if begun.status == ReviewPackageStatus.CLOSURE_PENDING:
            return begun.record
        raise ReviewNotClosable(begun.status)

    def _stored_outcome(self, review_id: str, request: CloseRequest) -> ClosureRecord:
        """4a2: the captured outcome; a body naming another one is refused."""
        record = self._repository.closure(review_id)
        if record is None or record.status != ReviewPackageStatus.CLOSURE_PENDING:
            package = self._repository.get(review_id)
            if package is None:
                raise ReviewPackageNotFound()
            raise ReviewNotClosable(package.status)
        if request.names_an_outcome and (
            request.final_status != record.final_status.value
            or _text(request.disposition) != record.disposition
        ):
            raise ClosureOutcomeFixed()
        return record

    def _retain(
        self, review_id: str, actor: str, record: ClosureRecord
    ) -> ClosureRecord:
        """Steps 4-5: generate, commit with stale Diffs removed, and mark "Closed"
        inside Export's commit lock. Any failure leaves "Closure pending" (4a1)."""
        package = self._repository.get(review_id)
        if package is None:
            raise ReviewPackageNotFound()
        attempt_at = self._clock()  # read once per attempt, before generating
        content = ClosureContent(
            record,
            attempt_at,
            self._repository.assessments(review_id),
            self._repository.comments(review_id),
        )
        files = self._export.generate(package, content)
        closed: list[ClosureRecord] = []

        def still_pending() -> None:
            """Inside the lock: only one attempt commits."""
            current = self._repository.get(review_id)
            if current is None:
                raise ReviewPackageNotFound()
            if current.status != ReviewPackageStatus.CLOSURE_PENDING:
                raise ReviewNotClosable(current.status)

        def finish(result: ExportResult) -> None:
            """Step 5, in the same lock hold as the commit."""
            done = record.model_copy(
                update={
                    "status": ReviewPackageStatus.CLOSED,
                    "closed_at_utc": attempt_at,
                    "folder": result.folder,
                    "folder_link": result.folder_link,
                    "revision": result.revision,
                    "files": result.files,
                }
            )
            event = _event(
                review_id,
                actor,
                REVIEW_CLOSED,
                f"{record.final_status.value} r{result.revision}",
                attempt_at,
            )
            if not self._repository.finish_closure(done, event):
                raise ReviewNotClosable(ReviewPackageStatus.CLOSED)
            closed.append(done)

        self._export.commit(
            package,
            files,
            f"Close review {review_id} for {package.jira_ticket_key}",
            remove_stale=True,
            before=still_pending,
            after=finish,
        )
        return closed[0]


def _log(review_id: str, outcome: str, code: str | None, revision: str | None) -> None:
    """One line per attempt; never the disposition, descriptions, answers, or
    comments (section 8.2.7)."""
    logger.info(
        "closure review_id=%r outcome=%s code=%s revision=%s",
        review_id,
        outcome,
        code,
        revision,
    )
