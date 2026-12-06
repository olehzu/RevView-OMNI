"""The Review Package and the review materials assembly attaches to it (design/rev.md).

Field names and values are the API contract: snake_case names, the use case's status
strings exactly, and lowercase Platform and Category spelled as the path segment.
"""

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class ReviewPackageStatus(StrEnum):
    """Define the Review Package lifecycle statuses exposed by the API."""

    IN_PREPARATION = "In preparation"
    MATERIALS_ASSEMBLED = "Materials assembled"
    PENDING_BUILD_VALIDATION = "Pending build validation"
    NOTIFIED = "Notified"
    """Spelled as UC-NOT-notify-reviewers spells it. Nothing here moves a package into
    it; until that use case is built, only seeded and test packages hold it (design/ass.md)."""
    CLOSURE_PENDING = "Closure pending"
    """The outcome is captured and the review frozen; the evidence is not yet retained
    in SVN (UC-CLS-close-review step 3, 4a1; design/cls.md)."""
    CLOSED = "Closed"
    """SVN confirmed the closure's commit (UC-CLS-close-review step 5, POST-1)."""


class Evidence(StrEnum):
    """Whether an external system answered. ``None`` on a package means not fetched yet."""

    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"


class Platform(StrEnum):
    """Identify a supported Platform by its SVN path segment."""

    SHARED = "shared"
    ALPHA = "alpha"
    BETA = "beta"


class Category(StrEnum):
    """The Code/Tools/Tests Category."""

    CODE = "code"
    TOOLS = "tools"
    TESTS = "tests"


class ChangedFile(BaseModel):
    """Record a file's SVN path, Revision, link, and last author for review."""

    path: str
    revision: str | None
    repository_link: str
    last_author: str | None = None


class Diff(BaseModel):
    """One Diff per Platform x Category the change touches (``BR-review-nine-parts``)."""

    platform: Platform
    category: Category
    diff: str
    changed_files: list[ChangedFile]


class JenkinsBuild(BaseModel):
    """Represent a Jenkins Build selected as evidence for a Review Package."""

    build_number: int
    name: str
    result: str
    built_at: datetime
    """UTC, serialized as ISO 8601 with ``Z``."""


class ReviewChecklistTab(BaseModel):
    """Identify the Changed Files included in one Platform's Review Section."""

    platform: Platform
    changed_files: list[str]


class ReviewChecklist(BaseModel):
    """Group the Review Sections for the Platforms touched by the change."""

    tabs: list[ReviewChecklistTab]


class ReviewRecord(BaseModel):
    """Identify the Review Record and link it to its package and Jira Ticket."""

    id: str
    review_id: str
    jira_ticket_key: str


class JiraTicketContext(BaseModel):
    """Capture Jira Ticket fields when the Review Package is created."""

    key: str
    title: str
    status: str
    owner: str
    assignee: str
    priority: str
    platforms: list[Platform]
    updated_at: datetime
    description: str | None


class AuditEvent(BaseModel):
    """Record an actor, action, outcome, and UTC timestamp for a Review Package."""

    event_id: str
    actor_identity: str
    action: str
    review_id: str
    result: str
    occurred_at_utc: datetime


class MissingMaterial(BaseModel):
    """A gap flagged for the author (extension 2a1, POST-2)."""

    path: str
    missing: Literal["revision"]


class ReviewPackage(BaseModel):
    """Hold the review context, lifecycle status, and observed integration evidence."""

    review_id: str
    status: ReviewPackageStatus
    jira_ticket_key: str
    jira_ticket: JiraTicketContext | None = None
    created_at: datetime | None = None
    """When the package was created, UTC; ``None`` for a package seeded at startup."""
    selected_platforms: list[Platform] = Field(default_factory=list)
    author_identity: str | None = None
    svn_branch: str | None = None
    svn_evidence: Evidence | None = None
    jenkins_evidence: Evidence | None = None
    diffs: list[Diff] = Field(default_factory=list)
    jenkins_builds: list[JenkinsBuild] = Field(default_factory=list)
    """Newest first."""
    preselected_build: int | None = None
    review_checklist: ReviewChecklist | None = None
    review_record: ReviewRecord | None = None
    missing: list[MissingMaterial] = Field(default_factory=list)
