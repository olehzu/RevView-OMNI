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
    Y = "Y"
    N = "N"
    NOT_APPLICABLE = "N/A"


class SectionResult(StrEnum):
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
