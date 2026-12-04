"""The Review Package and the review materials assembly attaches to it (design/rev.md).

Field names and values are the API contract: snake_case names, the use case's status
strings exactly, and lowercase Platform and Category spelled as the path segment.
"""

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class ReviewPackageStatus(StrEnum):
    IN_PREPARATION = "In preparation"
    MATERIALS_ASSEMBLED = "Materials assembled"
    PENDING_BUILD_VALIDATION = "Pending build validation"


class Evidence(StrEnum):
    """Whether an external system answered. ``None`` on a package means not fetched yet."""

    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"


class Platform(StrEnum):
    SHARED = "shared"
    ALPHA = "alpha"
    BETA = "beta"


class Category(StrEnum):
    """The Code/Tools/Tests Category."""

    CODE = "code"
    TOOLS = "tools"
    TESTS = "tests"


class ChangedFile(BaseModel):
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
    build_number: int
    name: str
    result: str
    built_at: datetime
    """UTC, serialized as ISO 8601 with ``Z``."""


class ReviewChecklistTab(BaseModel):
    platform: Platform
    changed_files: list[str]


class ReviewChecklist(BaseModel):
    tabs: list[ReviewChecklistTab]


class ReviewRecord(BaseModel):
    id: str
    review_id: str
    jira_ticket_key: str


class ReviewerAssignment(BaseModel):
    reviewer: str
    status: Literal["assigned", "accepted", "declined"] = "assigned"


class ReviewComment(BaseModel):
    id: str
    author: str
    body: str
    created_at: datetime


class ReviewFinding(BaseModel):
    id: str
    author: str
    description: str
    disposition: str | None = None
    created_at: datetime


class ReviewNotification(BaseModel):
    id: str
    recipient: str
    event: str
    sent_at: datetime | None = None


class ReviewExport(BaseModel):
    id: str
    svn_revision: str
    exported_at: datetime
    checklist_file: str
    record_file: str


class AuditEvent(BaseModel):
    id: str
    action: str
    actor: str
    occurred_at: datetime
    details: dict[str, str] = Field(default_factory=dict)


class MissingMaterial(BaseModel):
    """A gap flagged for the author (extension 2a1, POST-2)."""

    path: str
    missing: Literal["revision"]


class ReviewPackage(BaseModel):
    review_id: str
    status: ReviewPackageStatus
    jira_ticket_key: str
    jira_snapshot: "JiraSnapshot | None" = None
    jira_evidence: Evidence | None = None
    jira_entry_mode: Literal["jira", "manual"] = "jira"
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
    reviewer_assignments: list[ReviewerAssignment] = Field(default_factory=list)
    comments: list[ReviewComment] = Field(default_factory=list)
    findings: list[ReviewFinding] = Field(default_factory=list)
    notifications: list[ReviewNotification] = Field(default_factory=list)
    exports: list[ReviewExport] = Field(default_factory=list)
    audit_events: list[AuditEvent] = Field(default_factory=list)


class JiraSnapshot(BaseModel):
    key: str
    title: str
    description: str
    change_context: str | None = None
    status: str
    linked_requirements: list[str] = Field(default_factory=list)
    priority: str
    assignee: str | None
    owner: str
    platforms: list[Platform]
    updated_at: datetime


ReviewPackage.model_rebuild()
