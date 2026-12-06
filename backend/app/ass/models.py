"""Section Assessments (design/ass.md, Data model).

Field names and values are the API contract: snake_case names and the design's strings
exactly. Y, N, and N/A are the template's spelling of the glossary's Compliance Results
Compliant, Not compliant, and Not applicable.
"""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from app.rev.models import Platform


class ComplianceAnswer(StrEnum):
    """Represent the compliance answers used in the Review Checklist."""

    Y = "Y"
    N = "N"
    NOT_APPLICABLE = "N/A"


class SectionResult(StrEnum):
    """Represent the Reviewer's selected outcome for one Review Section."""

    PASS = "pass"
    FAIL = "fail"
    NEEDS_FOLLOW_UP = "needs follow-up"
    DEFERRED = "deferred"


FINAL_RESULTS = frozenset(
    {SectionResult.PASS, SectionResult.FAIL, SectionResult.NEEDS_FOLLOW_UP}
)
"""A final result needs a complete grid (5a); these are also the resolved states."""


class SectionState(StrEnum):
    """How a section reads for one Reviewer; only the final results are resolved."""

    UNASSESSED = "unassessed"
    IN_PROGRESS = "in progress"
    PASS = "pass"
    FAIL = "fail"
    NEEDS_FOLLOW_UP = "needs follow-up"
    DEFERRED = "deferred"


FOLLOW_UP_STATES = frozenset({SectionState.FAIL, SectionState.NEEDS_FOLLOW_UP})
"""A section state that makes the review need follow-up (4a). It is the derived state,
so a result that template drift reopens no longer counts (design/ass.md)."""


class FileAssessment(BaseModel):
    """Store answers by Checklist Item and an optional comment for one Changed File."""

    path: str
    answers: dict[str, ComplianceAnswer] = Field(default_factory=dict)
    """Checklist Item name -> answer; an item may be absent."""
    comment: str | None = None


class SectionAssessment(BaseModel):
    """One Reviewer's assessment of one Review Section (a Platform tab)."""

    review_id: str
    platform: Platform
    reviewer_identity: str
    result: SectionResult | None
    reason: str | None
    files: list[FileAssessment]
    version: int
    updated_at_utc: datetime


class ResolutionStatus(StrEnum):
    """A finding's disposition: open until the Author concurs or disputes (5a)."""

    OPEN = "open"
    CONCURRED = "concurred"
    DISPUTED = "disputed"


FOLLOW_UP_RESOLUTIONS = frozenset({ResolutionStatus.OPEN, ResolutionStatus.DISPUTED})
"""A finding in one of these makes the review need follow-up (step 5, 5a2)."""


class AuthorPosition(StrEnum):
    """Represent the Author's concurrence with or dispute of a finding."""

    CONCUR = "concur"
    DISPUTE = "dispute"


class ReviewComment(BaseModel):
    """A finding (UC-ASS-record-findings): what a Reviewer records against a section,
    optionally tied to a Checklist Item, a Changed File, and a line."""

    review_id: str
    finding_id: str
    """``F-<n>``, numbered in creation order within the review, never reused."""
    platform: Platform
    reviewer_identity: str
    description: str
    checklist_item: str | None
    file_path: str | None
    line: str | None
    """As the Reviewer typed it, for example ``42`` or ``40-48``; needs ``file_path``."""
    resolution_status: ResolutionStatus
    author_position: AuthorPosition | None
    author_response_text: str | None
    version: int
    created_at_utc: datetime
    updated_at_utc: datetime

    @property
    def number(self) -> int:
        """Return the numeric component of the finding ID for ordering."""
        return int(self.finding_id.removeprefix("F-"))
