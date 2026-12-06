"""Review Assessment's error codes (design/ass.md, API contract)."""

from app.cls.errors import CHECKLIST_TEMPLATE
from app.errors import AppError
from app.rev.models import ReviewPackageStatus


class ReviewNotOpenForAssessment(AppError):
    """PRE-2: only a "Notified" package is open for assessment; names the status."""

    def __init__(self, status: ReviewPackageStatus) -> None:
        super().__init__(
            409,
            "REVIEW_NOT_OPEN_FOR_ASSESSMENT",
            f'The review package is "{status}", not "Notified", '
            "so it is not open for assessment.",
        )


class ReviewSectionNotFound(AppError):
    def __init__(self) -> None:
        super().__init__(
            404,
            "REVIEW_SECTION_NOT_FOUND",
            "The review package has no Review Section for that Platform.",
        )


class ReviewTemplateUnavailable(AppError):
    """PRE-3: ``message`` names the problem, never the template's path."""

    def __init__(self, message: str) -> None:
        super().__init__(503, "REVIEW_TEMPLATE_UNAVAILABLE", message)

    @classmethod
    def because(cls, problem: str) -> "ReviewTemplateUnavailable":
        return cls(f"The {CHECKLIST_TEMPLATE} {problem}.")


class AssessmentInvalid(AppError):
    """``problem`` names what is wrong; nothing is saved."""

    def __init__(self, problem: str) -> None:
        super().__init__(422, "ASSESSMENT_INVALID", problem)


class AssessmentStale(AppError):
    def __init__(self) -> None:
        super().__init__(
            409,
            "ASSESSMENT_STALE",
            "The assessment was changed since it was read; reload it and try again.",
        )


class FindingInvalid(AppError):
    """``problem`` names what is wrong; nothing is saved."""

    def __init__(self, problem: str) -> None:
        super().__init__(422, "FINDING_INVALID", problem)


class FindingPossibleDuplicate(AppError):
    """3a1: names the matching open findings by id; nothing is saved."""

    def __init__(self, platform: str, finding_ids: list[str]) -> None:
        verb = "is" if len(finding_ids) == 1 else "are"
        super().__init__(
            409,
            "FINDING_POSSIBLE_DUPLICATE",
            f"{', '.join(finding_ids)} {verb} open in the {platform} section "
            "with the same file and Checklist Item",
        )


class FindingNotOpen(AppError):
    def __init__(self) -> None:
        super().__init__(
            409,
            "FINDING_NOT_OPEN",
            "The Author has already responded to this finding, "
            "so it can no longer be edited.",
        )


class FindingStale(AppError):
    def __init__(self) -> None:
        super().__init__(
            409,
            "FINDING_STALE",
            "The finding was changed since it was read; reload it and try again.",
        )


class FindingNotFound(AppError):
    def __init__(self) -> None:
        super().__init__(
            404, "FINDING_NOT_FOUND", "The review package has no such finding."
        )
