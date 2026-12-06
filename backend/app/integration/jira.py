"""Jira adapter interface and its Synthetic Data fake."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

from app.integration.common import IntegrationUnavailable


@dataclass(frozen=True)
class JiraTicket:
    """Carry Jira Ticket context across the Integration Gateway boundary."""

    key: str
    title: str
    status: str
    owner: str
    assignee: str
    priority: str
    platforms: tuple[str, ...]
    updated_at: datetime
    description: str | None


class JiraAdapter(Protocol):
    """Define the Integration Gateway contract for Jira Ticket lookup and listing."""

    def list_tickets(self) -> list[JiraTicket]:
        """Return the Jira Tickets available to the dashboard."""
        ...

    def get_ticket(self, ticket_key: str) -> JiraTicket | None:
        """Return one Jira Ticket, or ``None`` when the key is unknown."""
        ...


@dataclass
class FakeJiraAdapter:
    """Answers from Synthetic Data; every call can be made to simulate an outage."""

    tickets: Sequence[JiraTicket]
    fail_on: Collection[str] = ()
    calls: list[str] = field(default_factory=list)

    def _answer(self, method: str) -> None:
        """Raise an unavailable error when the simulated Jira operation is down."""
        self.calls.append(method)
        if method in self.fail_on:
            raise IntegrationUnavailable("Jira")

    def list_tickets(self) -> list[JiraTicket]:
        """Return synthetic dashboard tickets after checking availability."""
        self._answer("list_tickets")
        return list(self.tickets)

    def get_ticket(self, ticket_key: str) -> JiraTicket | None:
        """Return the synthetic ticket for the key, or None when absent."""
        self._answer("get_ticket")
        return next((t for t in self.tickets if t.key == ticket_key), None)
