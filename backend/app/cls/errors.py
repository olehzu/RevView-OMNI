"""The export's own error codes (design/cls.md, API contract)."""

from app.errors import AppError
from app.rev.models import ReviewPackageStatus

CHECKLIST_TEMPLATE = "Review Checklist template"
RECORD_TEMPLATE = "Review Record template"


class ReviewPackageNotExportable(AppError):
    """2a: only a package in "Materials assembled" is exported (OI-40, provisional)."""

    def __init__(self, status: ReviewPackageStatus) -> None:
        """Include the package's current status in the export eligibility error."""
        super().__init__(
            409,
            "REVIEW_PACKAGE_NOT_EXPORTABLE",
            f'The review package is "{status}", not "Materials assembled", '
            "so it cannot be exported.",
        )


class ExportTemplateUnavailable(AppError):
    """2b: names which template, never its path. Nothing is committed."""

    def __init__(self, template: str, problem: str) -> None:
        """Identify the template and the safe reason it cannot be used."""
        super().__init__(
            503, "EXPORT_TEMPLATE_UNAVAILABLE", f"The {template} {problem}."
        )


class ExportIncomplete(AppError):
    """3a: ``gap`` names what is missing. Nothing is committed."""

    def __init__(self, gap: str) -> None:
        """Identify the missing or invalid evidence that blocks export."""
        super().__init__(409, "EXPORT_INCOMPLETE", gap)


class ExportFileNotFound(AppError):
    """Step 5: not one of this package's export files, or not in SVN at that Revision."""

    def __init__(self) -> None:
        """Set the stable download error for an unavailable export artifact."""
        super().__init__(
            404,
            "EXPORT_FILE_NOT_FOUND",
            "That file is not in SVN at this export's Revision.",
        )


class ExportGenerationFailed(AppError):
    """3b: a document could not be generated. Nothing is committed."""

    def __init__(self) -> None:
        """Report document generation failure without exposing writer internals."""
        super().__init__(
            500,
            "EXPORT_GENERATION_FAILED",
            "The review documents could not be generated, so nothing was exported.",
        )
