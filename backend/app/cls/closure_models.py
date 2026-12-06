"""The ClosureRecord and its parts (UC-CLS-close-review; design/cls.md, API contract
and Data model).

Field names and values are the API contract. The record holds no finding description,
comment, or answer: those go only into the committed documents.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel

from app.ass.models import (
    AuthorPosition,
    ResolutionStatus,
    ReviewComment,
    SectionAssessment,
)
from app.rev.models import Platform, ReviewPackageStatus


class FinalStatus(StrEnum):
    """The closer's final review outcome (the use case's ``final_status``)."""

    PASS = "pass"
    FAIL = "fail"
    CLOSED_WITH_FINDINGS = "closed-with-findings"


class FindingEntry(BaseModel):
    """One finding as captured at step 3 (3a1)."""

    finding_id: str
    platform: Platform
    resolution_status: ResolutionStatus
    author_position: AuthorPosition | None


class FindingSummary(BaseModel):
    """The findings at step 3: how many in each status, and each one (3a1)."""

    counts: dict[ResolutionStatus, int]
    findings: list[FindingEntry]


class ClosureRecord(BaseModel):
    """The captured outcome and, once SVN confirms the commit, where it is retained.

    ``closed_at_utc``, ``folder``, ``folder_link``, ``revision``, and ``files`` are
    ``None`` until the review is "Closed".
    """

    review_id: str
    status: ReviewPackageStatus
    """"Closure pending" or "Closed"."""
    final_status: FinalStatus
    disposition: str | None
    findings_summary: FindingSummary
    closed_by: str
    """The person who captured the outcome at step 3, not a later retrier."""
    requested_at_utc: datetime
    closed_at_utc: datetime | None = None
    folder: str | None = None
    folder_link: str | None = None
    revision: str | None = None
    files: list[str] | None = None


@dataclass(frozen=True)
class ClosureContent:
    """What closure writes into the documents beyond export's fields (design/cls.md,
    Closure fields): the captured outcome, the attempt's time, and the stored
    assessments and findings."""

    record: ClosureRecord
    closed_at_utc: datetime
    """The clock, read once per attempt before generating; Date closed."""
    assessments: list[SectionAssessment]
    findings: list[ReviewComment]
    """Ordered by id."""
