"""Review Assessment's error codes (design/ass.md, API contract)."""

from app.cls.errors import CHECKLIST_TEMPLATE
from app.errors import AppError
from app.rev.models import ReviewPackageStatus


class ReviewNotOpenForAssessment(AppError):
    """PRE-2: only a "Notified" package is open for assessment; names the status."""

    def __init__(self, status: ReviewPackageStatus) -> None:
        """Include the current package status in the assessment conflict."""
        super().__init__(
            409,
            "REVIEW_NOT_OPEN_FOR_ASSESSMENT",
            f'The review package is "{status}", not "Notified", '
            "so it is not open for assessment.",
        )


class ReviewSectionNotFound(AppError):
    """Indicate that the package has no Review Section for the requested Platform."""

    def __init__(self) -> None:
        """Set the stable error for a missing Platform section."""
        super().__init__(
            404,
            "REVIEW_SECTION_NOT_FOUND",
            "The review package has no Review Section for that Platform.",
        )


class ReviewTemplateUnavailable(AppError):
    """PRE-3: ``message`` names the problem, never the template's path."""

    def __init__(self, message: str) -> None:
        """Use the caller's safe template diagnostic in the unavailable response."""
        super().__init__(503, "REVIEW_TEMPLATE_UNAVAILABLE", message)

    @classmethod
    def because(cls, problem: str) -> "ReviewTemplateUnavailable":
        """Build the checklist template error from a safe diagnostic."""
        return cls(f"The {CHECKLIST_TEMPLATE} {problem}.")


class AssessmentInvalid(AppError):
    """``problem`` names what is wrong; nothing is saved."""

    def __init__(self, problem: str) -> None:
        """Return the validation problem that prevented the assessment from being saved."""
        super().__init__(422, "ASSESSMENT_INVALID", problem)


class AssessmentStale(AppError):
    """Indicate that the Section Assessment has changed since it was read."""

    def __init__(self) -> None:
        """Tell the Reviewer to reload before resubmitting an assessment."""
        super().__init__(
            409,
            "ASSESSMENT_STALE",
            "The assessment was changed since it was read; reload it and try again.",
        )


class FindingInvalid(AppError):
    """``problem`` names what is wrong; nothing is saved."""

    def __init__(self, problem: str) -> None:
        """Return the validation problem that prevented the finding write."""
        super().__init__(422, "FINDING_INVALID", problem)


class FindingPossibleDuplicate(AppError):
    """3a1: names the matching open findings by id; nothing is saved."""

    def __init__(self, platform: str, finding_ids: list[str]) -> None:
        """Identify the Platform and matching open findings for confirmation."""
        verb = "is" if len(finding_ids) == 1 else "are"
        super().__init__(
            409,
            "FINDING_POSSIBLE_DUPLICATE",
            f"{', '.join(finding_ids)} {verb} open in the {platform} section "
            "with the same file and Checklist Item",
        )


class FindingNotOpen(AppError):
    """Indicate that a finding with a disposition cannot be edited."""

    def __init__(self) -> None:
        """Explain that an Author Response prevents further edits."""
        super().__init__(
            409,
            "FINDING_NOT_OPEN",
            "The Author has already responded to this finding, "
            "so it can no longer be edited.",
        )


class FindingStale(AppError):
    """Indicate that the finding version supplied by the caller is stale."""

    def __init__(self) -> None:
        """Tell the caller to reload before resubmitting a finding change."""
        super().__init__(
            409,
            "FINDING_STALE",
            "The finding was changed since it was read; reload it and try again.",
        )


class FindingNotFound(AppError):
    """Indicate that the requested finding is absent from the Review Package."""

    def __init__(self) -> None:
        """Set the stable error for an unknown finding within a review."""
        super().__init__(
            404, "FINDING_NOT_FOUND", "The review package has no such finding."
        )
