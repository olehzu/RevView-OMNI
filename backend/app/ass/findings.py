"""UC-ASS-record-findings: steps 2-5, with 2a, 3a, and 5a (design/ass.md).

A finding is a Review Comment recorded against one Review Section (a Platform tab),
optionally tied to a Checklist Item, a Changed File, and a line. Each change is saved
with its Audit Event under the repository lock, and a stale version is refused (8.2.8).
"""

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.ass.assessment import _platform, _tab, _text
from app.ass.criteria import ChecklistCriteria
from app.ass.errors import (
    FindingInvalid,
    FindingNotFound,
    FindingNotOpen,
    FindingPossibleDuplicate,
    FindingStale,
    ReviewNotOpenForAssessment,
)
from app.ass.models import AuthorPosition, ResolutionStatus, ReviewComment
from app.errors import AppError
from app.rev.assembly import ReviewPackageNotFound
from app.rev.models import (
    AuditEvent,
    ReviewChecklistTab,
    ReviewPackage,
    ReviewPackageStatus,
)
from app.rev.repository import (
    CommentCreate,
    CommentSave,
    ReviewPackageRepository,
)

logger = logging.getLogger(__name__)

RECORDED = "finding recorded"
EDITED = "finding edited"
RESPONDED = "author response recorded"
_OPEN_STATUS = ReviewPackageStatus.NOTIFIED


@dataclass(frozen=True)
class References:
    """What ties a finding to the section's evidence; every part is optional (2a)."""

    checklist_item: str | None
    file_path: str | None
    line: str | None


def finding_data(comment: ReviewComment) -> dict[str, Any]:
    """Serialize the finding and its timestamps for the API."""
    return comment.model_dump(mode="json")


def _check_snapshot(current: ReviewComment, version: int) -> None:
    """The replacement is built from ``current``, so the request must name its
    version. The store's locked check then compares against that same version, and
    nothing saved between the read and the write is overwritten (8.2.8)."""
    if current.version != version:
        raise FindingStale()


class FindingService:
    """Manage findings, Author Responses, and their versioned audit history."""

    def __init__(
        self,
        repository: ReviewPackageRepository,
        criteria: ChecklistCriteria,
        clock: Callable[[], datetime],
    ) -> None:
        """Use the supplied repository, checklist criteria reader, and clock."""
        self._repository = repository
        self._criteria = criteria
        self._clock = clock

    def _package(self, review_id: str) -> ReviewPackage:
        """Load the Review Package or raise its stable lookup error."""
        package = self._repository.get(review_id)
        if package is None:
            raise ReviewPackageNotFound()
        return package

    def _now(self) -> datetime:
        """Read the assessment clock and require a timezone-aware timestamp."""
        now = self._clock()
        if now.tzinfo is None:
            raise ValueError("The Review Assessment clock must return an aware time.")
        return now

    def _finding(self, review_id: str, finding_id: str) -> ReviewComment:
        """Load a finding by ID within the requested Review Package."""
        for comment in self._repository.comments(review_id):
            if comment.finding_id == finding_id:
                return comment
        raise FindingNotFound()

    def list(self, review_id: str, platform: str | None) -> dict[str, Any]:
        """The review's findings by id, or one section's; reads need no status."""
        package = self._package(review_id)
        found = self._repository.comments(review_id)
        if platform is not None:
            tab = _tab(package, _platform(platform))
            found = [c for c in found if c.platform == tab.platform]
        return {"findings": [finding_data(c) for c in found]}

    # Step 4, with 2a and 3a.

    def create(
        self,
        review_id: str,
        reviewer: str,
        platform: str,
        description: str | None,
        references: References,
        confirm_new: bool,
    ) -> dict[str, Any]:
        """Record a finding and its audit event in one repository write.

        Args:
            review_id: ID of the Notified Review Package.
            reviewer: Reviewer identity to record on the finding.
            platform: Platform whose Review Section contains the finding.
            description: Finding text entered by the Reviewer.
            references: Optional Checklist Item, Changed File, and line references.
            confirm_new: Whether the Reviewer chose to record a separate finding
                despite any open findings matching the section, item, and file.

        Returns:
            The serialized finding with its assigned ID and initial version.

        Raises:
            AppError: The review, section, references, description, or possible
                duplicate prevents the finding from being recorded.
            ValueError: The assessment clock returned a naive timestamp.
        """
        try:
            comment = self._create(
                review_id, reviewer, platform, description, references, confirm_new
            )
        except AppError as exc:
            _log(review_id, platform, None, "refused", exc.code)
            raise
        _log(review_id, platform, comment.finding_id, "recorded", None)
        return finding_data(comment)

    def _create(
        self,
        review_id: str,
        reviewer: str,
        platform: str,
        description: str | None,
        references: References,
        confirm_new: bool,
    ) -> ReviewComment:
        """Validate references and atomically allocate the finding number with its audit
        event.
        """
        # The save's order (Implementation rules): package, Platform, PRE-1, tab.
        package = self._package(review_id)
        section_platform = _platform(platform)
        if package.status != _OPEN_STATUS:
            raise ReviewNotOpenForAssessment(package.status)
        tab = _tab(package, section_platform)
        text = _required(description, "A finding needs a description.")
        checked = self._references(tab, references)

        def matches(stored: list[ReviewComment]) -> list[str]:
            """3a1: an open finding in the same section with the same file and item.
            Runs under the repository lock, so it reads and never changes ``stored``."""
            return [
                c.finding_id
                for c in sorted(stored, key=lambda c: c.number)
                if c.platform == tab.platform
                and c.resolution_status == ResolutionStatus.OPEN
                and c.file_path == checked.file_path
                and c.checklist_item == checked.checklist_item
            ]

        now = self._now()
        draft = ReviewComment(
            review_id=review_id,
            finding_id="F-0",  # numbered by the repository under its lock
            platform=tab.platform,
            reviewer_identity=reviewer,
            description=text,
            checklist_item=checked.checklist_item,
            file_path=checked.file_path,
            line=checked.line,
            resolution_status=ResolutionStatus.OPEN,
            author_position=None,
            author_response_text=None,
            version=1,
            created_at_utc=now,
            updated_at_utc=now,
        )
        created = self._repository.create_comment(
            draft,
            lambda c: _event(c, reviewer, RECORDED, now),
            _OPEN_STATUS,
            None if confirm_new else matches,
        )
        if created.outcome == CommentCreate.NOT_OPEN:
            # PRE-1 again, under the lock: the package left "Notified" since it was read.
            raise ReviewNotOpenForAssessment(self._package(review_id).status)
        if created.outcome == CommentCreate.DUPLICATE:
            raise FindingPossibleDuplicate(tab.platform.value, created.duplicates)
        assert created.comment is not None
        return created.comment

    # 3a2: the Reviewer edits or merges into an open finding.

    def edit(
        self,
        review_id: str,
        finding_id: str,
        reviewer: str,
        changes: dict[str, str | None],
        version: int,
    ) -> dict[str, Any]:
        """``changes`` holds only the fields the request named; ``None`` clears one."""
        try:
            comment = self._edit(review_id, finding_id, reviewer, changes, version)
        except AppError as exc:
            _log(review_id, None, finding_id, "refused", exc.code)
            raise
        _log(review_id, comment.platform.value, finding_id, "edited", None)
        return finding_data(comment)

    def _edit(
        self,
        review_id: str,
        finding_id: str,
        reviewer: str,
        changes: dict[str, str | None],
        version: int,
    ) -> ReviewComment:
        """Apply a version-checked partial edit to an open finding."""
        package = self._package(review_id)
        current = self._finding(review_id, finding_id)
        if package.status != _OPEN_STATUS:
            raise ReviewNotOpenForAssessment(package.status)
        _check_snapshot(current, version)
        if current.resolution_status != ResolutionStatus.OPEN:
            raise FindingNotOpen()
        tab = _tab(package, current.platform)

        description = current.description
        if "description" in changes:
            description = _required(
                changes["description"], "A finding needs a description."
            )
        merged = References(
            checklist_item=changes.get("checklist_item", current.checklist_item),
            file_path=changes.get("file_path", current.file_path),
            line=changes.get("line", current.line),
        )
        # The item is checked only when the edit changes it, so an edit of the wording
        # needs no template even when the page sends the stored item back.
        item_changed = _text(merged.checklist_item) != current.checklist_item
        checked = self._references(tab, merged, check_item=item_changed)
        now = self._now()
        edited = current.model_copy(
            update={
                "description": description,
                "checklist_item": checked.checklist_item,
                "file_path": checked.file_path,
                "line": checked.line,
                "version": version + 1,
                "updated_at_utc": now,
            }
        )
        self._save(edited, _event(edited, reviewer, EDITED, now), version)
        return edited

    # 5a: the Author concurs or disputes.

    def respond(
        self,
        review_id: str,
        finding_id: str,
        author: str,
        position: str | None,
        text: str | None,
        version: int,
    ) -> dict[str, Any]:
        """Record an Author Response against the supplied finding version.

        Args:
            review_id: ID of the Notified Review Package.
            finding_id: Finding ID within the Review Package.
            author: Actor recorded on the response's audit event.
            position: The Author's position, concur or dispute.
            text: Required explanation for the Author's position.
            version: Expected stored version of the finding.

        Returns:
            The serialized finding with the new disposition and version.

        Raises:
            AppError: The review, finding, response, or expected version prevents a save.
            ValueError: The assessment clock returned a naive timestamp.
        """
        try:
            comment = self._respond(
                review_id, finding_id, author, position, text, version
            )
        except AppError as exc:
            _log(review_id, None, finding_id, "refused", exc.code)
            raise
        _log(
            review_id,
            comment.platform.value,
            finding_id,
            comment.resolution_status.value,
            None,
        )
        return finding_data(comment)

    def _respond(
        self,
        review_id: str,
        finding_id: str,
        author: str,
        position: str | None,
        text: str | None,
        version: int,
    ) -> ReviewComment:
        """Translate the Author's position into the finding's disposition and save it."""
        package = self._package(review_id)
        current = self._finding(review_id, finding_id)
        if package.status != _OPEN_STATUS:
            raise ReviewNotOpenForAssessment(package.status)
        _check_snapshot(current, version)
        try:
            chosen = AuthorPosition(position) if position is not None else None
        except ValueError:
            chosen = None
        if chosen is None:
            raise FindingInvalid(
                "An Author Response needs a position: concur or dispute."
            )
        response = _required(text, "An Author Response needs text.")
        now = self._now()
        answered = current.model_copy(
            update={
                "author_position": chosen,
                "author_response_text": response,
                "resolution_status": ResolutionStatus.CONCURRED
                if chosen == AuthorPosition.CONCUR
                else ResolutionStatus.DISPUTED,
                "version": version + 1,
                "updated_at_utc": now,
            }
        )
        self._save(answered, _event(answered, author, RESPONDED, now), version)
        return answered

    def _save(self, comment: ReviewComment, event: AuditEvent, version: int) -> None:
        """Translate the repository's status and version checks into stable API errors."""
        if version < 0:
            raise FindingInvalid("The version cannot be negative.")
        outcome = self._repository.save_comment(comment, event, version, _OPEN_STATUS)
        if outcome == CommentSave.NOT_OPEN:
            raise ReviewNotOpenForAssessment(self._package(comment.review_id).status)
        if outcome == CommentSave.STALE:
            raise FindingStale()

    def _references(
        self, tab: ReviewChecklistTab, references: References, check_item: bool = True
    ) -> References:
        """2a: every reference is optional, but a line needs a file. The file and the
        Checklist Item are checked against the section's tab, as the grid's are. An
        edit that leaves the item alone keeps it unchecked, so it needs no template."""
        file_path = _text(references.file_path)
        line = _text(references.line)
        item = _text(references.checklist_item)
        if line is not None and file_path is None:
            raise FindingInvalid("A line needs the file it is in.")
        if file_path is not None and file_path not in tab.changed_files:
            raise FindingInvalid(
                f"The file {file_path} is not in the {tab.platform.value} section."
            )
        if item is not None and check_item:
            # 503 REVIEW_TEMPLATE_UNAVAILABLE when the items cannot be read.
            by_name = {i.casefold(): i for i in self._criteria.items(tab.platform)}
            matched = by_name.get(item.casefold())
            if matched is None:
                raise FindingInvalid(
                    f'"{item}" is not a Checklist Item of the '
                    f"{tab.platform.value} section."
                )
            item = matched
        return References(checklist_item=item, file_path=file_path, line=line)


def _required(value: str | None, problem: str) -> str:
    """Trim required text and report the caller-supplied validation error if it is
    blank.
    """
    text = _text(value)
    if text is None:
        raise FindingInvalid(problem)
    return text


def _event(
    comment: ReviewComment, actor: str, action: str, now: datetime
) -> AuditEvent:
    """Names the finding and its status; never its description or response (8.2.9)."""
    return AuditEvent(
        event_id=f"evt-{uuid.uuid4()}",
        actor_identity=actor,
        action=action,
        review_id=comment.review_id,
        result=f"{comment.finding_id}: {comment.resolution_status.value}",
        occurred_at_utc=now,
    )


def _log(
    review_id: str,
    platform: str | None,
    finding_id: str | None,
    outcome: str,
    code: str | None,
) -> None:
    """One line per change; never descriptions, responses, or references (8.2.7)."""
    logger.info(
        "finding review_id=%r platform=%r finding_id=%r outcome=%s code=%s",
        review_id,
        platform,
        finding_id,
        outcome,
        code,
    )
