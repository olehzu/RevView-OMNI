"""Synthetic Jira ticket endpoints for the review dashboard."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.integration.jira import FakeJiraAdapter
from app.main import app
from app.rev import fixtures
from app.rev.router import get_jira_adapter


@pytest.fixture
def client() -> Iterator[TestClient]:
    """Use the API with a Jira fake and restore dependency overrides afterward."""
    app.dependency_overrides[get_jira_adapter] = lambda: FakeJiraAdapter(
        tickets=fixtures.jira_tickets()
    )
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_dashboard_lists_synthetic_ticket_summaries(client: TestClient):
    """Verify that the dashboard lists synthetic ticket summaries."""
    response = client.get("/api/v1/jira-tickets")

    assert response.status_code == 200
    tickets = response.json()["data"]
    assert len(tickets) == 7
    assert tickets[0] == {
        "key": "TKT-1001",
        "title": "Prevent scheduler rollover after a missed timer tick",
        "status": "In Progress",
        "owner": "Synthetic Owner A",
    }


def test_detail_returns_selected_ticket(client: TestClient):
    """Verify that the detail endpoint returns the selected ticket."""
    response = client.get("/api/v1/jira-tickets/TKT-1004")

    assert response.status_code == 200
    assert response.json()["data"] == {
        "key": "TKT-1004",
        "title": "Validate configuration before loading the control profile",
        "status": "In Progress",
        "owner": "Synthetic Owner D",
        "assignee": "Synthetic Assignee D",
        "priority": "Medium",
        "platforms": ["shared", "beta"],
        "updated_at": "2026-11-28T12:00:00Z",
        "description": (
            "Reject an invalid control configuration before the profile is loaded, "
            "and report which configuration field needs correction."
        ),
    }


def test_unknown_ticket_has_stable_not_found_error(client: TestClient):
    """Verify that an unknown ticket has a stable not-found error."""
    response = client.get("/api/v1/jira-tickets/TKT-9999")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "JIRA_TICKET_NOT_FOUND"


def test_jira_outage_is_reported_as_unavailable_not_an_empty_list():
    """Return the Jira unavailable error when the dashboard cannot fetch tickets."""
    app.dependency_overrides[get_jira_adapter] = lambda: FakeJiraAdapter(
        tickets=fixtures.jira_tickets(), fail_on=["list_tickets"]
    )
    try:
        response = TestClient(app).get("/api/v1/jira-tickets")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "JIRA_UNAVAILABLE"
    assert response.json()["error"]["source"] == "Jira"
