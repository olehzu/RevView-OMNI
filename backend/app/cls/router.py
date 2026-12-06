"""The export and download endpoints for UC-CLS-export-review-artifacts, and the
closure endpoints for UC-CLS-close-review (design/cls.md, API contract).

The application boundary verifies the shared test identity and package ownership
for the synthetic demo (design/identity.md, OI-48). Corporate sign-on remains OI-23.
"""

from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime
from pathlib import PurePosixPath
from typing import Annotated, Any
from urllib.parse import quote

from fastapi import APIRouter, Body, Depends, Query, Response
from pydantic import BaseModel, Field

from app.ass.criteria import ChecklistCriteria
from app.cls.closure import CloseRequest, ClosureService, Seen, SeenSection
from app.cls.export import ExportService
from app.cls.settings import ExportSettings
from app.cls.templates import TemplateStore
from app.integration.svn import SvnAdapter
from app.rev.clock import utc_now
from app.rev.creation import SYNTHETIC_AUTHOR
from app.rev.repository import ReviewPackageRepository
from app.rev.router import get_repository, get_svn_adapter

# Read once at startup (section 8.2.6); empty template paths are allowed here.
_settings = ExportSettings.from_environment()


def get_export_settings() -> ExportSettings:
    """Return the export settings loaded at Application startup."""
    return _settings


router = APIRouter(prefix="/api/v1/review-packages")


@router.post("/{review_id}/export")
def export_review_artifacts(
    review_id: str,
    repository: Annotated[ReviewPackageRepository, Depends(get_repository)],
    svn: Annotated[SvnAdapter, Depends(get_svn_adapter)],
    settings: Annotated[ExportSettings, Depends(get_export_settings)],
) -> dict[str, Any]:
    """Export the package's Review Checklist, Review Record, and Diffs to SVN."""
    service = ExportService(repository, TemplateStore(settings), svn, settings.prefix)
    return {"data": asdict(service.export(review_id))}


_CONTENT_TYPES = {
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".diff": "text/plain; charset=utf-8",
}


_MAX_REVISION = 2**31 - 1


def _attachment(name: str) -> str:
    """``Content-Disposition`` with the plain and the RFC 5987 file name, because the
    checklist's name has spaces. Headers are sent as latin-1, so the plain name keeps
    ASCII only ("?" for the rest) and ``filename*`` carries the real name."""
    ascii_name = name.encode("ascii", "replace").decode("ascii")
    plain = ascii_name.replace("\\", "\\\\").replace('"', '\\"')
    return f"attachment; filename=\"{plain}\"; filename*=UTF-8''{quote(name, safe='')}"


# ``{name:path}`` so a name holding "/" or ".." still reaches the service's allowlist
# and gets EXPORT_FILE_NOT_FOUND, not the router's generic NOT_FOUND (design/cls.md).
@router.get("/{review_id}/export/files/{name:path}")
def download_export_file(
    review_id: str,
    name: str,
    # The upper bound is svn_revnum_t's range where ``long`` is 32-bit; a larger number
    # can make svn report a syntax error, which would read as an outage.
    revision: Annotated[int, Query(gt=0, le=_MAX_REVISION)],
    repository: Annotated[ReviewPackageRepository, Depends(get_repository)],
    svn: Annotated[SvnAdapter, Depends(get_svn_adapter)],
    settings: Annotated[ExportSettings, Depends(get_export_settings)],
) -> Response:
    """Step 5: the committed file itself, not the envelope; errors keep the envelope
    (section 8.2.3)."""
    service = ExportService(repository, TemplateStore(settings), svn, settings.prefix)
    content = service.read_file(review_id, name, revision)
    return Response(
        content=content,
        media_type=_CONTENT_TYPES.get(PurePosixPath(name).suffix.lower()),
        headers={"Content-Disposition": _attachment(name)},
    )


def get_closure_clock() -> Callable[[], datetime]:
    """Supply the replaceable UTC clock for closure (section 8.2.2)."""
    return utc_now


def closer_identity() -> str:
    """The closer is the server-configured synthetic Author on the shared demo account
    (design/cls.md, Implementation rules); "Moderator" becomes checkable once the
    Identity component knows roles. Tests override it."""
    return SYNTHETIC_AUTHOR


def get_closure_service(
    repository: Annotated[ReviewPackageRepository, Depends(get_repository)],
    svn: Annotated[SvnAdapter, Depends(get_svn_adapter)],
    settings: Annotated[ExportSettings, Depends(get_export_settings)],
    clock: Annotated[Callable[[], datetime], Depends(get_closure_clock)],
) -> ClosureService:
    """Closure over Export's generation and commit and the template's Checklist
    Items, from export's template settings."""
    templates = TemplateStore(settings)
    return ClosureService(
        repository,
        ExportService(repository, templates, svn, settings.prefix),
        ChecklistCriteria(templates),
        clock,
    )


class SeenFindingBody(BaseModel):
    """A finding as the closer's page showed it."""

    finding_id: str
    version: int


class SeenSectionBody(BaseModel):
    """A saved assessment as the closer's page showed it."""

    platform: str
    reviewer_identity: str
    state: str


class SeenBody(BaseModel):
    """What the closer's page showed (design/cls.md, Closure checks)."""

    findings: list[SeenFindingBody] = Field(default_factory=list)
    sections: list[SeenSectionBody] = Field(default_factory=list)


class CloseReviewBody(BaseModel):
    """From "Notified", the outcome and ``seen``; from "Closure pending", nothing."""

    final_status: str | None = None
    disposition: str | None = None
    seen: SeenBody = Field(default_factory=SeenBody)


@router.post("/{review_id}/closure")
def close_review(
    review_id: str,
    service: Annotated[ClosureService, Depends(get_closure_service)],
    closer: Annotated[str, Depends(closer_identity)],
    body: Annotated[CloseReviewBody | None, Body()] = None,
) -> dict[str, Any]:
    """Close the review and retain its evidence, or retry retaining it (4a2)."""
    given = body or CloseReviewBody()
    request = CloseRequest(
        final_status=given.final_status,
        disposition=given.disposition,
        seen=Seen(
            findings=frozenset((f.finding_id, f.version) for f in given.seen.findings),
            sections=frozenset(
                SeenSection(s.platform, s.reviewer_identity, s.state)
                for s in given.seen.sections
            ),
        ),
    )
    return {"data": service.close(review_id, closer, request).model_dump(mode="json")}


@router.get("/{review_id}/closure")
def get_closure(
    review_id: str,
    service: Annotated[ClosureService, Depends(get_closure_service)],
) -> dict[str, Any]:
    """The review's ClosureRecord, pending or closed."""
    return {"data": service.get(review_id).model_dump(mode="json")}
