"""Read-only Jira Integration Gateway adapters for review creation."""

from dataclasses import dataclass
from typing import Protocol

from app.integration.common import IntegrationUnavailable


@dataclass(frozen=True)
class JiraTicket:
    key: str
    title: str
    description: str
    status: str
    linked_requirements: tuple[str, ...]
    priority: str
    assignee: str | None
    owner: str
    platforms: tuple[str, ...]
    updated_at: str


class JiraAdapter(Protocol):
    def list_tickets(self) -> list[JiraTicket]: ...

    def get_ticket(self, ticket_key: str) -> JiraTicket | None: ...


class FakeJiraAdapter:
    """Synthetic Jira adapter used by the local app and automated tests."""

    source = "Jira"

    def __init__(self, tickets: list[JiraTicket]) -> None:
        self.tickets = tickets
        self.fail = False
        self.calls: list[str] = []

    def _check_available(self) -> None:
        if self.fail:
            raise IntegrationUnavailable(self.source)

    def list_tickets(self) -> list[JiraTicket]:
        self._check_available()
        self.calls.append("list_tickets")
        return list(self.tickets)

    def get_ticket(self, ticket_key: str) -> JiraTicket | None:
        self._check_available()
        self.calls.append("get_ticket")
        return next((ticket for ticket in self.tickets if ticket.key == ticket_key), None)
