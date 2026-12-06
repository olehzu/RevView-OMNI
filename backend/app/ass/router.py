"""Expose Review Section assessments and findings through the review API.

The Application verifies the shared demo account and package access before
dispatching requests. The router validates request shape and delegates review
rules to AssessmentService and FindingService. The services use the synthetic
actor supplied by the identity dependency. Participant role checks are specified
by SEC-role-based-review-access (design/ass.md).
"""

from collections.abc import Callable
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.ass.assessment import AssessmentService, FileEntry
from app.ass.criteria import ChecklistCriteria
from app.ass.findings import FindingService, References
from app.ass.identity import caller_identity
from app.cls.router import get_export_settings
from app.cls.settings import ExportSettings
from app.cls.templates import TemplateStore
from app.rev.clock import utc_now
from app.rev.repository import ReviewPackageRepository
from app.rev.router import get_repository

router = APIRouter(prefix="/api/v1/review-packages")


def get_clock() -> Callable[[], datetime]:
    """Supply the UTC clock used to timestamp assessment and finding writes."""
    return utc_now


def get_assessment_service(
    repository: Annotated[ReviewPackageRepository, Depends(get_repository)],
    settings: Annotated[ExportSettings, Depends(get_export_settings)],
    clock: Annotated[Callable[[], datetime], Depends(get_clock)],
) -> AssessmentService:
    """The Checklist Items come from export's template setting; no second one."""
    return AssessmentService(
        repository, ChecklistCriteria(TemplateStore(settings)), clock
    )


Service = Annotated[AssessmentService, Depends(get_assessment_service)]
Caller = Annotated[str, Depends(caller_identity)]


class FileAssessmentRequest(BaseModel):
    """Accept Checklist Item answers and an optional comment for a Changed File."""

    path: str
    answers: dict[str, str] = Field(default_factory=dict)
    comment: str | None = None


class SaveAssessmentRequest(BaseModel):
    """Accept the full Section Assessment and its expected stored version."""

    files: list[FileAssessmentRequest] = Field(default_factory=list)
    result: str | None = None
    reason: str | None = None
    version: int


def get_finding_service(
    repository: Annotated[ReviewPackageRepository, Depends(get_repository)],
    settings: Annotated[ExportSettings, Depends(get_export_settings)],
    clock: Annotated[Callable[[], datetime], Depends(get_clock)],
) -> FindingService:
    """Build the finding service with the configured checklist criteria and clock."""
    return FindingService(repository, ChecklistCriteria(TemplateStore(settings)), clock)


Findings = Annotated[FindingService, Depends(get_finding_service)]


class CreateFindingRequest(BaseModel):
    """Description is optional here so a missing one is ``FINDING_INVALID``."""

    platform: str
    description: str | None = None
    checklist_item: str | None = None
    file_path: str | None = None
    line: str | None = None
    confirm_new: bool = False


class EditFindingRequest(BaseModel):
    """Only the fields sent change; an explicit ``null`` clears an optional one."""

    description: str | None = None
    checklist_item: str | None = None
    file_path: str | None = None
    line: str | None = None
    version: int


class AuthorResponseRequest(BaseModel):
    """Accept a position and response text against a specific finding version."""

    position: str | None = None
    text: str | None = None
    version: int


@router.get("/{review_id}/review-sections")
def list_review_sections(review_id: str, service: Service) -> dict[str, Any]:
    """Step 1: the package's Review Sections and each Reviewer's progress."""
    return {"data": service.sections(review_id)}


@router.get("/{review_id}/review-sections/{platform}")
def get_review_section(
    review_id: str, platform: str, service: Service, caller: Caller
) -> dict[str, Any]:
    """Step 2: the section's Checklist Items, evidence, and alerts (3a1)."""
    return {"data": service.section(review_id, platform, caller)}


@router.put("/{review_id}/review-sections/{platform}/assessment")
def save_assessment(
    review_id: str,
    platform: str,
    body: SaveAssessmentRequest,
    service: Service,
    caller: Caller,
) -> dict[str, Any]:
    """Step 5, and 5a1 for a final result over a grid with gaps."""
    return {
        "data": service.save(
            review_id,
            platform,
            caller,
            [FileEntry(f.path, f.answers, f.comment) for f in body.files],
            body.result,
            body.reason,
            body.version,
        )
    }


@router.get("/{review_id}/findings")
def list_findings(
    review_id: str, findings: Findings, platform: str | None = None
) -> dict[str, Any]:
    """UC-ASS-record-findings POST-2: every participant sees the findings."""
    return {"data": findings.list(review_id, platform)}


@router.post("/{review_id}/findings", status_code=201)
def record_finding(
    review_id: str, body: CreateFindingRequest, findings: Findings, caller: Caller
) -> dict[str, Any]:
    """Steps 3-4; 3a1 when an open finding matches and confirm_new is not set."""
    return {
        "data": findings.create(
            review_id,
            caller,
            body.platform,
            body.description,
            References(body.checklist_item, body.file_path, body.line),
            body.confirm_new,
        )
    }


@router.patch("/{review_id}/findings/{finding_id}")
def edit_finding(
    review_id: str,
    finding_id: str,
    body: EditFindingRequest,
    findings: Findings,
    caller: Caller,
) -> dict[str, Any]:
    """3a2: edit an open finding, or merge a new one's wording into it."""
    fields = ("description", "checklist_item", "file_path", "line")
    changes = {f: getattr(body, f) for f in fields if f in body.model_fields_set}
    return {"data": findings.edit(review_id, finding_id, caller, changes, body.version)}


@router.put("/{review_id}/findings/{finding_id}/author-response")
def record_author_response(
    review_id: str,
    finding_id: str,
    body: AuthorResponseRequest,
    findings: Findings,
    caller: Caller,
) -> dict[str, Any]:
    """5a: the Author concurs or disputes; the finding stays listed."""
    return {
        "data": findings.respond(
            review_id, finding_id, caller, body.position, body.text, body.version
        )
    }
