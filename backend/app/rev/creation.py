"""UC-REV-create-review: validate and create a Review Package in memory."""

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import uuid4

from app.errors import AppError
from app.integration.jira import JiraAdapter
from app.rev.clock import utc_now
from app.rev.models import (
    AuditEvent,
    JiraTicketContext,
    Platform,
    ReviewPackage,
    ReviewPackageStatus,
    ReviewRecord,
)
from app.rev.repository import ReviewPackageRepository

SYNTHETIC_AUTHOR = "Synthetic Author"


class ReviewCreationService:
    def __init__(
        self,
        repository: ReviewPackageRepository,
        jira: JiraAdapter,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._repository = repository
        self._jira = jira
        self._clock = clock or utc_now

    def create(
        self,
        ticket_key: str,
        selected_platforms: list[str],
        author_identity: str = SYNTHETIC_AUTHOR,
    ) -> ReviewPackage:
        platforms = self._validated_platforms(selected_platforms)
        ticket = self._jira.get_ticket(ticket_key)
        if ticket is None:
            raise AppError(
                404, "JIRA_TICKET_NOT_FOUND", "That Jira Ticket was not found."
            )
        if ticket.description is None or not ticket.description.strip():
            raise AppError(
                422,
                "JIRA_TICKET_INCOMPLETE",
                "This Jira Ticket is missing its description.",
            )

        now = self._clock()
        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("The Review Preparation clock must return an aware time.")
        review_id = f"rev-{uuid4().hex}"
        package = ReviewPackage(
            review_id=review_id,
            status=ReviewPackageStatus.IN_PREPARATION,
            jira_ticket_key=ticket.key,
            jira_ticket=JiraTicketContext(
                key=ticket.key,
                title=ticket.title,
                status=ticket.status,
                owner=ticket.owner,
                assignee=ticket.assignee,
                priority=ticket.priority,
                platforms=[Platform(platform) for platform in ticket.platforms],
                updated_at=ticket.updated_at.astimezone(UTC),
                description=ticket.description,
            ),
            created_at=now.astimezone(UTC),
            selected_platforms=platforms,
            author_identity=author_identity,
            review_record=ReviewRecord(
                id="rr-" + review_id.removeprefix("rev-"),
                review_id=review_id,
                jira_ticket_key=ticket.key,
            ),
        )
        event = AuditEvent(
            event_id="evt-" + review_id.removeprefix("rev-"),
            actor_identity=author_identity,
            action="review_package_created",
            review_id=review_id,
            result="success",
            occurred_at_utc=now.astimezone(UTC),
        )
        if not self._repository.create(package, event):
            raise AppError(
                409,
                "REVIEW_PACKAGE_ID_CONFLICT",
                "A review package with that id already exists. Try again.",
            )
        return package

    @staticmethod
    def _validated_platforms(values: list[str]) -> list[Platform]:
        supported = [platform.value for platform in Platform]
        if not values or any(value not in supported for value in values):
            choices = ", ".join(supported)
            raise AppError(
                422,
                "PLATFORM_UNSUPPORTED",
                f"Choose one or more supported Platforms: {choices}.",
            )
        return list(dict.fromkeys(Platform(value) for value in values))
