"""Review Section endpoints for UC-ASS-assess-review-section (design/ass.md, API contract).

The router checks the request's shape only; ``AssessmentService`` validates it. Sign-in
is not built yet (``SEC-authenticated-access``), so like the other routes this runs on a
developer's machine with Synthetic Data, and every caller counts as assigned. When it
lands, the reads need a participant and the save needs an assigned Reviewer
(``SEC-role-based-review-access``). The caller's identity never comes from the body.
"""

from collections.abc import Callable
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.ass.assessment import AssessmentService, FileEntry
from app.ass.criteria import ChecklistCriteria
from app.ass.identity import caller_identity
from app.cls.router import get_export_settings
from app.cls.settings import ExportSettings
from app.cls.templates import TemplateStore
from app.rev.clock import utc_now
from app.rev.repository import ReviewPackageRepository
from app.rev.router import get_repository

router = APIRouter(prefix="/api/v1/review-packages")


def get_clock() -> Callable[[], datetime]:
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
    path: str
    answers: dict[str, str] = Field(default_factory=dict)
    comment: str | None = None


class SaveAssessmentRequest(BaseModel):
    files: list[FileAssessmentRequest] = Field(default_factory=list)
    result: str | None = None
    reason: str | None = None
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
