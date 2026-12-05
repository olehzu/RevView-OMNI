"""The export endpoint for UC-CLS-export-review-artifacts (design/cls.md, API contract).

Sign-in is not built yet (``SEC-authenticated-access``), so like the other routes this
runs on a developer's machine with Synthetic Data. When it lands, this route gets no
exemption, and the caller must be the package's Author (OI-48, provisional).
"""

from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.cls.export import ExportService
from app.cls.settings import ExportSettings
from app.cls.templates import TemplateStore
from app.integration.svn import SvnAdapter
from app.rev.repository import ReviewPackageRepository
from app.rev.router import get_repository, get_svn_adapter

# Read once at startup (section 8.2.6); empty template paths are allowed here.
_settings = ExportSettings.from_environment()


def get_export_settings() -> ExportSettings:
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
