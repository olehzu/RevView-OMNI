"""What every Integration Gateway adapter shares."""

import re


class IntegrationUnavailable(Exception):
    """An external system did not answer. ``source`` names it, for example "SVN".

    Every adapter raises this, and only this, when its system fails, so the failure
    is reported as unavailable and never as empty or passing (section 8.2.1).
    """

    def __init__(self, source: str) -> None:
        """Identify the external system that could not supply evidence."""
        super().__init__(f"{source} is unavailable")
        self.source = source


class IntegrationRefused(Exception):
    """An external system answered but refused a write (authorization or a lock).
    ``source`` names it, for example "SVN".

    Kept apart from ``IntegrationUnavailable`` so the caller is told to fix access,
    not to retry (design/cls.md, extension 4a1).
    """

    def __init__(self, source: str) -> None:
        """Identify the external system that refused the write."""
        super().__init__(f"{source} refused the commit")
        self.source = source


def contains_ticket_key(text: str, ticket_key: str) -> bool:
    """True when ``text`` contains the Jira Ticket key, case-sensitive, not preceded by a
    letter or digit and not followed by a digit.

    "SYN-1-timer-fix" contains "SYN-1"; "SYN-10-cleanup" and "ASYN-1-refactor" do not
    (design/rev.md).
    """
    pattern = r"(?<![A-Za-z0-9])" + re.escape(ticket_key) + r"(?!\d)"
    return re.search(pattern, text) is not None
