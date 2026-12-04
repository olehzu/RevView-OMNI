"""Review package endpoints for review creation and material assembly.

The router validates the request shape and nothing else. v0.1.0 has no authentication
(``SEC-authenticated-access`` is deferred), so it must run on a developer's machine only.
"""

from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends
from fastapi import status as http_status
from pydantic import BaseModel

from app.errors import AppError
from app.integration.jenkins import FakeJenkinsAdapter, JenkinsAdapter
from app.integration.jira import FakeJiraAdapter, JiraAdapter, JiraTicket
from app.integration.svn import FakeSvnAdapter, SvnAdapter
from app.integration.svn_cli import CliSvnAdapter, settings_from_environment
from app.rev import fixtures
from app.rev.assembly import AssemblyService, ReviewPackageNotFound
from app.rev.models import (
    AuditEvent,
    Evidence,
    JiraSnapshot,
    Platform,
    ReviewPackage,
    ReviewPackageStatus,
    ReviewRecord,
)
from app.rev.repository import PostgresReviewPackageRepository, ReviewPackageStore

# Read once at startup; a missing required setting stops the Application (8.2.6).
_svn_settings = settings_from_environment()

_repository: PostgresReviewPackageRepository | None = None


def get_repository() -> PostgresReviewPackageRepository:
    global _repository
    if _repository is None:
        _repository = PostgresReviewPackageRepository()
        if not _repository.list():
            _repository.save(fixtures.review_package())
            for package in fixtures.listing_review_packages():
                _repository.save(package)
            if _svn_settings is not None:
                for package in fixtures.sandbox_review_packages():
                    _repository.save(package)
    return _repository


def get_svn_adapter() -> SvnAdapter:
    if _svn_settings is not None:
        return CliSvnAdapter(_svn_settings)
    return FakeSvnAdapter(branches=fixtures.svn_branches())


def get_jenkins_adapter() -> JenkinsAdapter:
    return FakeJenkinsAdapter(
        builds=fixtures.jenkins_builds() + fixtures.sandbox_jenkins_builds()
    )


_jira_adapter = FakeJiraAdapter(fixtures.jira_tickets())


def get_jira_adapter() -> JiraAdapter:
    return _jira_adapter


Repository = Annotated[ReviewPackageStore, Depends(get_repository)]

router = APIRouter(prefix="/api/v1/review-packages")


jira_router = APIRouter(prefix="/api/v1/jira-tickets")


class CreateReviewRequest(BaseModel):
    entry_mode: Literal["jira", "manual"] = "jira"
    ticket_key: str | None = None
    platforms: list[Platform] | None = None
    manual_title: str | None = None
    manual_description: str | None = None
    manual_change_context: str | None = None


def _ticket_summary(ticket: JiraTicket) -> dict[str, Any]:
    return {
        "key": ticket.key,
        "title": ticket.title,
        "status": ticket.status,
        "owner": ticket.owner,
        "priority": ticket.priority,
        "updated_at": ticket.updated_at,
    }


def _ticket_detail(ticket: JiraTicket) -> dict[str, Any]:
    return {
        **_ticket_summary(ticket),
        "description": ticket.description,
        "change_context": None,
        "assignee": ticket.assignee,
        "linked_requirements": list(ticket.linked_requirements),
        "platforms": list(ticket.platforms),
    }


@jira_router.get("")
def list_jira_tickets(
    jira: Annotated[JiraAdapter, Depends(get_jira_adapter)],
    owner: str | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    tickets = jira.list_tickets()
    if owner:
        tickets = [ticket for ticket in tickets if ticket.owner == owner]
    if status:
        tickets = [ticket for ticket in tickets if ticket.status == status]
    return {"data": [_ticket_summary(ticket) for ticket in tickets]}


@jira_router.get("/{ticket_key}")
def get_jira_ticket(
    ticket_key: str,
    jira: Annotated[JiraAdapter, Depends(get_jira_adapter)],
) -> dict[str, Any]:
    ticket = jira.get_ticket(ticket_key)
    if ticket is None:
        raise AppError(404, "JIRA_TICKET_NOT_FOUND", "That Jira Ticket could not be found.")
    return {"data": _ticket_detail(ticket)}


def _envelope(package: ReviewPackage) -> dict[str, Any]:
    return {"data": package.model_dump(mode="json")}


@router.get("")
def list_review_packages(repository: Repository) -> dict[str, Any]:
    """Return the review package summaries used by the package index."""
    return {"data": [package.model_dump(mode="json") for package in repository.list()]}


@router.post("", status_code=http_status.HTTP_201_CREATED)
def create_review_package(
    request: CreateReviewRequest,
    repository: Repository,
    jira: Annotated[JiraAdapter, Depends(get_jira_adapter)],
) -> dict[str, Any]:
    """Create a package from a verified Jira Ticket or manual fallback."""
    manual = request.entry_mode == "manual"
    mode: Literal["jira", "manual"] = "manual" if manual else "jira"
    if manual:
        if not request.ticket_key or not request.manual_title or not request.manual_description:
            raise AppError(
                422,
                "VALIDATION_FAILED",
                "Manual entry requires a ticket key, title, and description.",
            )
        now = datetime.now(UTC)
        snapshot = JiraSnapshot(
            key=request.ticket_key.strip(),
            title=request.manual_title.strip(),
            description=request.manual_description.strip(),
            change_context=(
                request.manual_change_context.strip()
                if request.manual_change_context
                else None
            ),
            status="Manual entry",
            linked_requirements=[],
            priority="Unspecified",
            assignee=None,
            owner="manual.author",
            platforms=request.platforms or [Platform.SHARED],
            updated_at=now,
        )
        ticket_key = snapshot.key
        evidence = Evidence.UNAVAILABLE
    else:
        if not request.ticket_key:
            raise AppError(422, "VALIDATION_FAILED", "A Jira Ticket key is required.")
        ticket = jira.get_ticket(request.ticket_key)
        if ticket is None:
            raise AppError(404, "JIRA_TICKET_NOT_FOUND", "That Jira Ticket could not be found.")
        if not ticket.description.strip():
            raise AppError(
                422,
                "JIRA_TICKET_INCOMPLETE",
                "This Jira Ticket is missing its description.",
            )
        selected = request.platforms or [Platform(value) for value in ticket.platforms]
        snapshot = JiraSnapshot(
            key=ticket.key,
            title=ticket.title,
            description=ticket.description,
            change_context=None,
            status=ticket.status,
            linked_requirements=list(ticket.linked_requirements),
            priority=ticket.priority,
            assignee=ticket.assignee,
            owner=ticket.owner,
            platforms=selected,
            updated_at=datetime.fromisoformat(ticket.updated_at),
        )
        ticket_key = ticket.key
        evidence = Evidence.AVAILABLE

    selected_platforms = snapshot.platforms
    if not selected_platforms:
        raise AppError(422, "PLATFORM_UNSUPPORTED", "Select at least one supported Platform.")
    review_id = f"rev-{uuid4().hex[:12]}"
    package = ReviewPackage(
        review_id=review_id,
        status=ReviewPackageStatus.IN_PREPARATION,
        jira_ticket_key=ticket_key,
        jira_snapshot=snapshot,
        jira_evidence=evidence,
        jira_entry_mode=mode,
        review_record=ReviewRecord(
            id=f"rr-{review_id.removeprefix('rev-')}",
            review_id=review_id,
            jira_ticket_key=ticket_key,
        ),
    )
    repository.save_with_audit(
        package,
        AuditEvent(
            id=f"audit-{uuid4().hex[:12]}",
            action="review_created",
            actor="synthetic.author",
            occurred_at=datetime.now(UTC),
            details={"entry_mode": mode, "jira_ticket_key": ticket_key},
        ),
    )
    return _envelope(package)


@router.post("/{review_id}/assembly")
def assemble_materials(
    review_id: str,
    repository: Repository,
    svn: Annotated[SvnAdapter, Depends(get_svn_adapter)],
    jenkins: Annotated[JenkinsAdapter, Depends(get_jenkins_adapter)],
) -> dict[str, Any]:
    """Assemble the review materials for a package in "In preparation"."""
    return _envelope(AssemblyService(repository, svn, jenkins).assemble(review_id))


@router.get("/{review_id}")
def get_review_package(review_id: str, repository: Repository) -> dict[str, Any]:
    """The stored review package."""
    package = repository.get(review_id)
    if package is None:
        raise ReviewPackageNotFound()
    return _envelope(package)
