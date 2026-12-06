"""UC-ASS-assess-review-section: steps 1, 2, and 5, with 3a1 and 5a1 (design/ass.md).

A Review Section is one tab of the package's Review Checklist (``OI-45``). Progress,
the section state, and ``needs_follow_up`` are derived from the stored assessments and
findings each time they are read; no package status is added.
"""

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.ass.criteria import ChecklistCriteria
from app.ass.errors import (
    AssessmentInvalid,
    AssessmentStale,
    ReviewNotOpenForAssessment,
    ReviewSectionNotFound,
)
from app.ass.models import (
    FINAL_RESULTS,
    FOLLOW_UP_RESOLUTIONS,
    FOLLOW_UP_STATES,
    ComplianceAnswer,
    FileAssessment,
    SectionAssessment,
    SectionResult,
    SectionState,
)
from app.errors import AppError
from app.rev.assembly import ReviewPackageNotFound
from app.rev.models import (
    AuditEvent,
    ChangedFile,
    Evidence,
    Platform,
    ReviewChecklistTab,
    ReviewPackage,
    ReviewPackageStatus,
)
from app.rev.repository import AssessmentSave, ReviewPackageRepository

logger = logging.getLogger(__name__)

SAVED = "section assessment saved"
_PLATFORMS = list(Platform)


@dataclass(frozen=True)
class FileEntry:
    """One row of the grid as the request gives it; checked by ``save``."""

    path: str
    answers: dict[str, str]
    comment: str | None


@dataclass(frozen=True)
class Grid:
    """What completeness is measured against: the tab's files and current items."""

    paths: list[str]
    items: list[str]

    def gaps(self, assessment: SectionAssessment) -> list[tuple[str, str]]:
        """List unanswered (Changed File path, Checklist Item) pairs in grid order."""
        answered = {f.path: f.answers for f in assessment.files}
        return [
            (path, item)
            for path in self.paths
            for item in self.items
            if item not in answered.get(path, {})
        ]

    @property
    def total(self) -> int:
        """Count the cells in the current per-file compliance grid."""
        return len(self.paths) * len(self.items)

    def state(self, assessment: SectionAssessment | None) -> SectionState:
        """A final result over a grid with gaps reads as in progress, the stored result
        kept, so drift in the template never leaves a section resolved (Key decisions)."""
        if assessment is None:
            return SectionState.UNASSESSED
        if assessment.result is None:
            return SectionState.IN_PROGRESS
        if assessment.result in FINAL_RESULTS and self.gaps(assessment):
            return SectionState.IN_PROGRESS
        return SectionState(assessment.result.value)

    def progress(self, assessment: SectionAssessment | None) -> dict[str, Any]:
        """Report the derived state and count answers against the current grid."""
        gaps = self.gaps(assessment) if assessment else None
        return {
            "state": self.state(assessment),
            "answered": self.total - len(gaps) if gaps is not None else 0,
            "total": self.total,
        }


def _platform(value: str) -> Platform:
    """An unknown Platform in the path is 404, not the framework's 422."""
    try:
        return Platform(value)
    except ValueError:
        raise ReviewSectionNotFound() from None


def _tab(package: ReviewPackage, platform: Platform) -> ReviewChecklistTab:
    """Resolve a Platform to its Review Section or report that the section is missing."""
    tabs = package.review_checklist.tabs if package.review_checklist else []
    for tab in tabs:
        if tab.platform == platform:
            return tab
    raise ReviewSectionNotFound()


def _tabs(package: ReviewPackage) -> list[ReviewChecklistTab]:
    """Return the package's Review Sections in checklist order."""
    tabs = package.review_checklist.tabs if package.review_checklist else []
    return sorted(tabs, key=lambda t: _PLATFORMS.index(t.platform))


def assessment_data(assessment: SectionAssessment, grid: Grid) -> dict[str, Any]:
    """A saved assessment as the API returns it, with its derived state."""
    return {
        "platform": assessment.platform,
        "reviewer_identity": assessment.reviewer_identity,
        "result": assessment.result,
        "reason": assessment.reason,
        "files": [f.model_dump(mode="json") for f in assessment.files],
        "version": assessment.version,
        "updated_at_utc": assessment.updated_at_utc,
        "state": grid.state(assessment),
    }


def _gap_data(gaps: list[tuple[str, str]]) -> list[dict[str, str]]:
    """Serialize unanswered cells for the assessment response."""
    return [{"path": path, "checklist_item": item} for path, item in gaps]


def _alerts(package: ReviewPackage, tab: ReviewChecklistTab) -> list[dict[str, str]]:
    """3a1, from the stored package only; alerts never block a save (Key decisions)."""
    alerts = [
        {
            "kind": "missing_revision",
            "detail": f"The Changed File {m.path} has no Revision.",
        }
        for m in package.missing
        if m.path in tab.changed_files
    ]
    if package.svn_evidence != Evidence.AVAILABLE:
        alerts.append(
            {
                "kind": "svn_unavailable",
                "detail": "SVN evidence was not available when the materials "
                "were assembled.",
            }
        )
    if package.jenkins_evidence != Evidence.AVAILABLE:
        alerts.append(
            {
                "kind": "jenkins_unavailable",
                "detail": "Jenkins evidence was not available when the materials "
                "were assembled.",
            }
        )
    if package.preselected_build is None:
        alerts.append(
            {
                "kind": "no_build",
                "detail": "The package has no preselected Jenkins Build.",
            }
        )
    if not tab.changed_files:
        alerts.append(
            {"kind": "no_files", "detail": "This Review Section lists no Changed File."}
        )
    return alerts


class AssessmentService:
    """Read Review Section evidence and save versioned Reviewer assessments."""

    def __init__(
        self,
        repository: ReviewPackageRepository,
        criteria: ChecklistCriteria,
        clock: Callable[[], datetime],
    ) -> None:
        """Use the supplied repository, template criteria reader, and assessment clock."""
        self._repository = repository
        self._criteria = criteria
        self._clock = clock

    def _package(self, review_id: str) -> ReviewPackage:
        """Load a Review Package or raise its stable lookup error."""
        package = self._repository.get(review_id)
        if package is None:
            raise ReviewPackageNotFound()
        return package

    def _grid(self, tab: ReviewChecklistTab) -> Grid:
        """Build the compliance grid from the section's files and current template
        items.
        """
        return Grid(
            paths=list(tab.changed_files), items=self._criteria.items(tab.platform)
        )

    def sections(self, review_id: str) -> dict[str, Any]:
        """Step 1: one entry per checklist tab, each Reviewer's progress in it."""
        package = self._package(review_id)
        saved = self._repository.assessments(review_id)
        sections = []
        # UC-ASS-record-findings step 5 and 5a2: an open or disputed finding.
        needs_follow_up = any(
            c.resolution_status in FOLLOW_UP_RESOLUTIONS
            for c in self._repository.comments(review_id)
        )
        for tab in _tabs(package):
            grid = self._grid(tab)
            entries = [
                {"reviewer_identity": a.reviewer_identity, **grid.progress(a)}
                for a in saved
                if a.platform == tab.platform
            ]
            # 4a: any Reviewer's section reads fail or needs follow-up.
            needs_follow_up |= any(e["state"] in FOLLOW_UP_STATES for e in entries)
            sections.append({"platform": tab.platform, "assessments": entries})
        return {"sections": sections, "needs_follow_up": needs_follow_up}

    def section(self, review_id: str, platform: str, reviewer: str) -> dict[str, Any]:
        """Step 2: the checklist criteria and the section's evidence, and 3a1."""
        package = self._package(review_id)
        tab = _tab(package, _platform(platform))
        grid = self._grid(tab)
        saved = [
            a
            for a in self._repository.assessments(review_id)
            if a.platform == tab.platform
        ]
        own = next((a for a in saved if a.reviewer_identity == reviewer), None)
        diffs = [d for d in package.diffs if d.platform == tab.platform]
        files: dict[str, ChangedFile] = {
            f.path: f for d in diffs for f in d.changed_files
        }
        build = next(
            (
                b
                for b in package.jenkins_builds
                if b.build_number == package.preselected_build
            ),
            None,
        )
        return {
            "platform": tab.platform,
            "status": package.status,
            "checklist_items": grid.items,
            "changed_files": [
                files[path].model_dump(mode="json")
                if path in files
                else {
                    "path": path,
                    "revision": None,
                    "repository_link": "",
                    "last_author": None,
                }
                for path in tab.changed_files
            ],
            "diffs": [d.model_dump(mode="json") for d in diffs],
            "preselected_build": package.preselected_build,
            "preselected_build_summary": build.model_dump(mode="json")
            if build
            else None,
            "alerts": _alerts(package, tab),
            "assessment": assessment_data(own, grid) if own else None,
            "version": own.version if own else 0,
            "gaps": _gap_data(grid.gaps(own))
            if own
            else _gap_data([(p, i) for p in grid.paths for i in grid.items]),
            "assessments": [assessment_data(a, grid) for a in saved],
        }

    def save(
        self,
        review_id: str,
        platform: str,
        reviewer: str,
        files: list[FileEntry],
        result: str | None,
        reason: str | None,
        version: int,
    ) -> dict[str, Any]:
        """Replace the Reviewer's assessment and record its audit event.

        Args:
            review_id: ID of a Notified Review Package.
            platform: Platform whose Review Section is being assessed.
            reviewer: Identity used to scope the assessment.
            files: Complete replacement set of file answers and comments.
            result: Requested Section Result, if one was selected.
            reason: Reviewer note required when the result is deferred.
            version: Expected stored version. Use zero for the first save.

        Returns:
            The saved assessment, derived progress, and unanswered grid cells.
            The result_applied flag indicates whether a requested final result
            could be saved with the grid.

        Raises:
            AppError: The package, section, template, inputs, or version prevent a save.
            ValueError: The assessment clock returned a naive timestamp.
        """
        try:
            data = self._save(
                review_id, platform, reviewer, files, result, reason, version
            )
        except AppError as exc:
            _log(review_id, platform, "refused", exc.code)
            raise
        _log(review_id, platform, data["progress"]["state"], None)
        return data

    def _save(
        self,
        review_id: str,
        platform: str,
        reviewer: str,
        files: list[FileEntry],
        result: str | None,
        reason: str | None,
        version: int,
    ) -> dict[str, Any]:
        """Validate and atomically store an assessment with its audit event."""
        package = self._package(review_id)
        section_platform = _platform(platform)
        if package.status != ReviewPackageStatus.NOTIFIED:
            raise ReviewNotOpenForAssessment(package.status)
        tab = _tab(package, section_platform)
        grid = self._grid(tab)

        requested = _result(result)
        reason = _text(reason)
        if requested == SectionResult.DEFERRED and reason is None:
            raise AssessmentInvalid("A deferred section needs a reason.")
        if version < 0:
            raise AssessmentInvalid("The version cannot be negative.")
        entries = _file_assessments(files, tab, grid.items)

        now = self._clock()
        if now.tzinfo is None:
            raise ValueError("The Review Assessment clock must return an aware time.")
        assessment = SectionAssessment(
            review_id=review_id,
            platform=section_platform,
            reviewer_identity=reviewer,
            result=requested,
            reason=reason,
            files=entries,
            version=version + 1,
            updated_at_utc=now,
        )
        gaps = grid.gaps(assessment)
        # 5a1: a final result over a grid with gaps saves the grid with no result.
        applied = not (requested in FINAL_RESULTS and gaps)
        if not applied:
            assessment = assessment.model_copy(update={"result": None})
        state = grid.state(assessment)
        event = AuditEvent(
            event_id=f"evt-{uuid.uuid4()}",
            actor_identity=reviewer,
            action=SAVED,
            review_id=review_id,
            result=f"{section_platform.value}: {state.value}",
            occurred_at_utc=now,
        )
        outcome = self._repository.save_assessment(
            assessment, event, version, open_status=ReviewPackageStatus.NOTIFIED
        )
        if outcome == AssessmentSave.NOT_OPEN:
            # PRE-2 again, under the lock: the package left "Notified" since it was read.
            raise ReviewNotOpenForAssessment(self._package(review_id).status)
        if outcome == AssessmentSave.STALE:
            raise AssessmentStale()
        return {
            "assessment": assessment_data(assessment, grid),
            "progress": grid.progress(assessment),
            "gaps": _gap_data(gaps),
            "result_applied": applied,
        }


def _text(value: str | None) -> str | None:
    """Text fields are trimmed; blank is absent (Implementation rules)."""
    if value is None:
        return None
    return value.strip() or None


def _result(value: str | None) -> SectionResult | None:
    """Parse the optional Section Result or report an unsupported value."""
    if value is None:
        return None
    try:
        return SectionResult(value)
    except ValueError:
        allowed = ", ".join(r.value for r in SectionResult)
        raise AssessmentInvalid(
            f'The result "{value}" is not one of {allowed}, or none.'
        ) from None


def _file_assessments(
    files: list[FileEntry], tab: ReviewChecklistTab, items: list[str]
) -> list[FileAssessment]:
    """4: every path in the tab, every item in its Checklist Items, every answer Y, N,
    or N/A; item names match ignoring case and are stored as the template spells them."""
    by_name = {item.casefold(): item for item in items}
    allowed = ", ".join(a.value for a in ComplianceAnswer)
    seen: set[str] = set()
    entries = []
    for entry in files:
        if entry.path not in tab.changed_files:
            raise AssessmentInvalid(
                f"The file {entry.path} is not in the {tab.platform.value} section."
            )
        if entry.path in seen:
            raise AssessmentInvalid(f"The file {entry.path} is listed twice.")
        seen.add(entry.path)
        answers: dict[str, ComplianceAnswer] = {}
        for name, answer in entry.answers.items():
            item = by_name.get(name.strip().casefold())
            if item is None:
                raise AssessmentInvalid(
                    f'"{name}" is not a Checklist Item of the '
                    f"{tab.platform.value} section."
                )
            if item in answers:
                raise AssessmentInvalid(
                    f'The Checklist Item "{item}" is answered twice for {entry.path}.'
                )
            try:
                answers[item] = ComplianceAnswer(answer)
            except ValueError:
                raise AssessmentInvalid(
                    f'The answer "{answer}" is not one of {allowed}.'
                ) from None
        entries.append(
            FileAssessment(
                path=entry.path, answers=answers, comment=_text(entry.comment)
            )
        )
    return entries


def _log(review_id: str, platform: str, outcome: str, code: str | None) -> None:
    """One line per save; never comments, reasons, or answers (section 8.2.7)."""
    logger.info(
        "assessment review_id=%r platform=%r outcome=%s code=%s",
        review_id,
        platform,
        outcome,
        code,
    )
