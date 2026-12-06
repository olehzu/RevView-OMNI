"""Review package endpoints for UC-REV-assemble-materials (design/rev.md, API contract).

The application boundary verifies the shared demo identity and package ownership
(design/identity.md). Corporate sign-on remains OI-23.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.errors import AppError
from app.identity import Identity, require_demo_user
from app.integration.jenkins import FakeJenkinsAdapter, JenkinsAdapter
from app.integration.jira import FakeJiraAdapter, JiraAdapter, JiraTicket
from app.integration.svn import FakeSvnAdapter, SvnAdapter
from app.integration.svn_cli import CliSvnAdapter, settings_from_environment
from app.rev import fixtures
from app.rev.assembly import AssemblyService, ReviewPackageNotFound
from app.rev.creation import SYNTHETIC_AUTHOR, ReviewCreationService
from app.rev.models import ReviewPackage
from app.rev.repository import ReviewPackageRepository

# Keep the original synthetic package available to the existing package page.
# Read once at startup; a missing required setting stops the Application (8.2.6).
_svn_settings = settings_from_environment()

# Seeded at startup, because UC-REV-create-review is not built yet.
_repository = ReviewPackageRepository()
_repository.save(fixtures.review_package())
# Assessment needs a "Notified" package; UC-NOT-notify-reviewers is not built yet.
_repository.save(fixtures.notified_review_package())
if _svn_settings is not None:
    # Demo: one package per fake ticket in the local SVN sandbox.
    for package in fixtures.sandbox_review_packages():
        _repository.save(package)

ticket_router = APIRouter(prefix="/api/v1/jira-tickets")


def get_repository() -> ReviewPackageRepository:
    """Return the process-wide repository seeded for the demo."""
    return _repository


def get_jira_adapter() -> JiraAdapter:
    """Provide the Jira adapter backed by Synthetic Data tickets."""
    return FakeJiraAdapter(tickets=fixtures.jira_tickets())


def get_svn_adapter() -> SvnAdapter:
    """Choose the configured SVN sandbox adapter or the Synthetic Data adapter."""
    if _svn_settings is not None:
        return CliSvnAdapter(_svn_settings)
    return FakeSvnAdapter(branches=fixtures.svn_branches())


def get_jenkins_adapter() -> JenkinsAdapter:
    """Provide synthetic Jenkins Build evidence for seeded and sandbox packages."""
    return FakeJenkinsAdapter(
        builds=fixtures.jenkins_builds() + fixtures.sandbox_jenkins_builds()
    )


Repository = Annotated[ReviewPackageRepository, Depends(get_repository)]


def require_review_access(
    request: Request,
    repository: Repository,
    principal: Annotated[Identity, Depends(require_demo_user)],
) -> None:
    """Require package ownership for a verified principal, allowing shared seed
    packages.
    """
    review_id = request.path_params.get("review_id")
    if review_id is None:
        return
    package = repository.get(review_id)
    # Existing synthetic fixtures belong to the one shared demo Author.
    if package is not None and package.author_identity not in (
        None,
        SYNTHETIC_AUTHOR,
        principal.user_id,
    ):
        raise AppError(
            403, "REVIEW_ACCESS_DENIED", "You cannot access this review package."
        )


router = APIRouter(prefix="/api/v1/review-packages")


def _ticket_summary(ticket: JiraTicket) -> dict[str, str]:
    """Select the Jira Ticket fields displayed on a dashboard tile."""
    return {
        "key": ticket.key,
        "title": ticket.title,
        "status": ticket.status,
        "owner": ticket.owner,
    }


def _ticket_data(ticket: JiraTicket) -> dict[str, Any]:
    """Build the detailed Jira Ticket data for the dashboard detail panel."""
    return {
        **_ticket_summary(ticket),
        "assignee": ticket.assignee,
        "priority": ticket.priority,
        "platforms": list(ticket.platforms),
        "updated_at": ticket.updated_at,
        "description": ticket.description,
    }


@ticket_router.get("")
def list_tickets(
    jira: Annotated[JiraAdapter, Depends(get_jira_adapter)],
) -> dict[str, Any]:
    """List Synthetic Data tickets for the dashboard."""
    return {"data": [_ticket_summary(ticket) for ticket in jira.list_tickets()]}


@ticket_router.get("/{ticket_key}")
def get_ticket(
    ticket_key: str,
    jira: Annotated[JiraAdapter, Depends(get_jira_adapter)],
) -> dict[str, Any]:
    """Retrieve one Jira Ticket for the detail panel."""
    ticket = jira.get_ticket(ticket_key)
    if ticket is None:
        raise AppError(404, "JIRA_TICKET_NOT_FOUND", "That Jira Ticket was not found.")
    return {"data": _ticket_data(ticket)}


def _envelope(package: ReviewPackage) -> dict[str, Any]:
    """Serialize the Review Package into the standard success envelope."""
    return {"data": package.model_dump(mode="json")}


class CreateReviewRequest(BaseModel):
    """Accept the Jira Ticket key and the Author's selected Platforms."""

    project_ticket: str
    platforms: list[str]


@router.post("", status_code=201)
def create_review_package(
    body: CreateReviewRequest,
    repository: Repository,
    jira: Annotated[JiraAdapter, Depends(get_jira_adapter)],
    principal: Annotated[Identity, Depends(require_demo_user)],
) -> dict[str, Any]:
    """Create a Review Package from server-retrieved Jira context."""
    package = ReviewCreationService(repository, jira).create(
        body.project_ticket, body.platforms, author_identity=principal.user_id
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
