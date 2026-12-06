"""UC-REV-create-review tests for the in-memory demo workflow."""

from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.integration.jenkins import FakeJenkinsAdapter
from app.integration.jira import FakeJiraAdapter
from app.integration.svn import FakeSvnAdapter
from app.main import app
from app.rev import fixtures
from app.rev.repository import ReviewPackageRepository
from app.rev.router import (
    get_jenkins_adapter,
    get_jira_adapter,
    get_repository,
    get_svn_adapter,
)

CREATE = "/api/v1/review-packages"
REVIEW_ID = "rev-00000000000000000000000000000001"


@pytest.fixture
def world(
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[tuple[TestClient, ReviewPackageRepository, FakeJiraAdapter]]:
    """Wire a clean repository and synthetic integrations into the creation API."""
    repository = ReviewPackageRepository()
    jira = FakeJiraAdapter(tickets=fixtures.jira_tickets())
    app.dependency_overrides[get_repository] = lambda: repository
    app.dependency_overrides[get_jira_adapter] = lambda: jira
    app.dependency_overrides[get_svn_adapter] = lambda: FakeSvnAdapter(
        branches=fixtures.svn_branches()
    )
    app.dependency_overrides[get_jenkins_adapter] = lambda: FakeJenkinsAdapter(
        builds=fixtures.jenkins_builds()
    )
    monkeypatch.setattr("app.rev.creation.uuid4", lambda: UUID(int=1))
    try:
        yield TestClient(app), repository, jira
    finally:
        app.dependency_overrides.clear()


def _create(client: TestClient, ticket_key: str = "TKT-1001"):
    """Submit a Review Package creation request for the chosen Jira Ticket."""
    return client.post(
        CREATE,
        json={"project_ticket": ticket_key, "platforms": ["shared", "alpha"]},
    )


def test_create_then_assemble_tkt_1001_and_preserve_creation_data(world):
    """Verify that assembly preserves the context captured during review creation."""
    client, repository, _ = world

    created = _create(client)

    assert created.status_code == 201
    data = created.json()["data"]
    assert data["review_id"] == REVIEW_ID
    assert data["status"] == "In preparation"
    assert data["jira_ticket_key"] == "TKT-1001"
    assert data["selected_platforms"] == ["shared", "alpha"]
    assert data["author_identity"] == "Synthetic Author"
    assert data["jira_ticket"]["key"] == "TKT-1001"
    assert data["jira_ticket"]["description"]
    assert data["review_record"] == {
        "id": "rr-00000000000000000000000000000001",
        "review_id": REVIEW_ID,
        "jira_ticket_key": "TKT-1001",
    }

    events = repository.audit_events()
    assert len(events) == 1
    assert events[0].event_id == "evt-00000000000000000000000000000001"
    assert events[0].actor_identity == "Synthetic Author"
    assert events[0].action == "review_package_created"
    assert events[0].review_id == REVIEW_ID
    assert events[0].occurred_at_utc.tzinfo == UTC

    assembled = client.post(f"{CREATE}/{REVIEW_ID}/assembly")

    assert assembled.status_code == 200
    assembled_data = assembled.json()["data"]
    assert assembled_data["status"] == "Materials assembled"
    assert assembled_data["svn_branch"] == "TKT-1001-timer-fix"
    assert [
        (diff["platform"], diff["category"]) for diff in assembled_data["diffs"]
    ] == [
        ("shared", "tools"),
        ("alpha", "code"),
        ("alpha", "tests"),
    ]
    assert assembled_data["review_record"] == data["review_record"]
    assert assembled_data["selected_platforms"] == ["shared", "alpha"]
    assert client.get(f"{CREATE}/{REVIEW_ID}").json()["data"] == assembled_data


def test_create_rejects_ticket_without_description_and_saves_nothing(world):
    """Reject a Jira Ticket without a description and leave the repository untouched."""
    client, repository, jira = world
    ticket = next(ticket for ticket in jira.tickets if ticket.key == "TKT-1001")
    jira.tickets = [
        replace(ticket, description="   ") if item.key == ticket.key else item
        for item in jira.tickets
    ]

    response = _create(client)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "JIRA_TICKET_INCOMPLETE"
    assert repository.get(REVIEW_ID) is None
    assert repository.audit_events() == []


@pytest.mark.parametrize("platforms", [[], ["unknown"]])
def test_create_rejects_invalid_platform_selection(world, platforms):
    """Reject an empty or unsupported Platform selection."""
    client, repository, _ = world

    response = client.post(
        CREATE, json={"project_ticket": "TKT-1001", "platforms": platforms}
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "PLATFORM_UNSUPPORTED"
    assert repository.get(REVIEW_ID) is None
    assert repository.audit_events() == []


def test_create_rejects_unknown_ticket(world):
    """Return a stable error for an unknown Jira Ticket."""
    client, repository, _ = world

    response = _create(client, "TKT-9999")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "JIRA_TICKET_NOT_FOUND"
    assert repository.get(REVIEW_ID) is None
    assert repository.audit_events() == []


def test_duplicate_review_id_does_not_overwrite_package_or_add_audit_event(world):
    """Verify that duplicate review ID does not overwrite package or add audit event."""
    client, repository, _ = world
    first = _create(client)
    original = repository.get(REVIEW_ID)

    duplicate = _create(client)

    assert first.status_code == 201
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "REVIEW_PACKAGE_ID_CONFLICT"
    assert repository.get(REVIEW_ID) == original
    assert len(repository.audit_events()) == 1


def test_create_audit_timestamp_is_utc():
    """Store the review creation audit timestamp in UTC."""
    from app.rev.creation import ReviewCreationService

    repository = ReviewPackageRepository()
    jira = FakeJiraAdapter(tickets=fixtures.jira_tickets())
    fixed_time = datetime(2026, 12, 2, 20, 0, tzinfo=UTC)
    ReviewCreationService(repository, jira, clock=lambda: fixed_time).create(
        "TKT-1001", ["shared"]
    )

    assert repository.audit_events()[0].occurred_at_utc == fixed_time


def test_created_package_records_its_creation_time_in_utc_from_the_clock():
    """Verify that created package records its creation time in UTC from the clock."""
    from app.rev.creation import ReviewCreationService

    repository = ReviewPackageRepository()
    jira = FakeJiraAdapter(tickets=fixtures.jira_tickets())
    central = timezone(timedelta(hours=-6))
    fixed_time = datetime(2026, 12, 2, 14, 0, tzinfo=central)

    package = ReviewCreationService(repository, jira, clock=lambda: fixed_time).create(
        "TKT-1001", ["shared"]
    )

    assert package.created_at == datetime(2026, 12, 2, 20, 0, tzinfo=UTC)
    assert package.created_at.tzinfo == UTC
    stored = repository.get(package.review_id)
    assert stored is not None and stored.created_at == package.created_at


def test_a_seeded_package_has_no_creation_time():
    """Verify that a seeded package has no creation time."""
    assert fixtures.review_package().created_at is None
