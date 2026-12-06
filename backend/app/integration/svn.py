"""SVN adapter interface and its Synthetic Data fake.

The real sandbox adapter replaces ``FakeSvnAdapter`` behind ``SvnAdapter`` (design/rev.md).
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol
from urllib.parse import quote

from app.integration.common import (
    IntegrationRefused,
    IntegrationUnavailable,
    contains_ticket_key,
)


@dataclass(frozen=True)
class SvnChangedFile:
    """One Changed File on an SVN Branch, as SVN reports it."""

    path: str
    """Full repository path, ``<category>/<platform>/branches/<branch>/…``."""
    revision: str | None
    """The Revision, or ``None`` when SVN has none for the file (extension 2a)."""
    repository_link: str
    diff: str
    """The SVN-generated diff output for this file (``BR-svn-diff-required``)."""
    last_author: str | None = None
    """The SVN author of the file's latest Revision on the branch, or ``None`` when SVN has none."""


class SvnAdapter(Protocol):
    """Define SVN evidence reads and atomic artifact writes for the Integration Gateway."""

    def find_branches(self, ticket_key: str) -> list[str]:
        """Names of the SVN Branches whose name contains the Jira Ticket key."""
        ...

    def changed_files(self, branch: str) -> list[SvnChangedFile]:
        """Changed Files on the branch, across every ``<category>/<platform>/branches/<branch>`` root."""
        ...

    def repository_link(self, path: str) -> str:
        """The repository link of ``path``, built from the adapter's link base with no
        SVN call, the same way Changed File links are built (design/cls.md)."""
        ...

    def commit_files(
        self, folder: str, files: Mapping[str, bytes], message: str
    ) -> str:
        """Put every file, by name, in ``folder`` in one commit and return its Revision.

        Creates ``folder`` and its missing parents, and replaces files that already
        exist. Returns only after SVN confirms the commit (extension 4a2). Raises
        ``IntegrationUnavailable`` when SVN did not answer and ``IntegrationRefused``
        when it refused the write (extension 4a1).
        """
        ...

    def read_file(self, path: str, revision: int) -> bytes | None:
        """The file's bytes at ``revision``, unchanged (UC-CLS-export-review-artifacts
        step 5, design/cls.md).

        Returns ``None`` when SVN reports that ``path`` does not exist at that Revision,
        including a Revision above the head. Raises ``IntegrationUnavailable`` for
        anything else, so an outage is never reported as a missing file (section 8.2.1).
        """
        ...


def check_commit_paths(folder: str, names: Collection[str]) -> None:
    """Refuse a folder or file name that could commit outside ``folder``.

    The callers build these from validated values; this is the adapter's own guard
    (``SI-svn-write``). ``@`` is refused because SVN reads it as a peg revision.
    """
    segments = folder.split("/")
    for segment in [*segments, *names]:
        if (
            segment in ("", ".", "..")
            or any(c in segment for c in "/\\@")
            or any(ord(c) < 32 for c in segment)
        ):
            raise ValueError(f"not a safe SVN path segment: {segment!r}")


@dataclass(frozen=True)
class FakeCommit:
    """One commit the fake accepted, so a test can inspect what was sent."""

    folder: str
    files: dict[str, bytes]
    message: str
    revision: str


@dataclass
class FakeSvnAdapter:
    """Answers from Synthetic Data (``CO-sandbox-development``, section 8.2.10).

    ``branches`` maps each SVN Branch name to its Changed Files. Every method named in
    ``fail_on`` raises ``IntegrationUnavailable("SVN")``, as an outage would, and every
    method in ``refuse_on`` raises ``IntegrationRefused("SVN")``. ``calls`` records each
    method called, and ``commits`` each accepted commit, so a test can see what was asked.
    """

    branches: Mapping[str, Sequence[SvnChangedFile]]
    fail_on: Collection[str] = ()
    refuse_on: Collection[str] = ()
    link_base: str = "https://svn.example.invalid/repo"
    head_revision: int = 2040
    calls: list[str] = field(default_factory=list)
    commits: list[FakeCommit] = field(default_factory=list)

    def _answer(self, method: str) -> None:
        """Raise an unavailable error when the simulated SVN operation is down."""
        self.calls.append(method)
        if method in self.fail_on:
            raise IntegrationUnavailable("SVN")
        if method in self.refuse_on:
            raise IntegrationRefused("SVN")

    def find_branches(self, ticket_key: str) -> list[str]:
        """Return fixture branch names that contain the Jira Ticket key."""
        self._answer("find_branches")
        return [name for name in self.branches if contains_ticket_key(name, ticket_key)]

    def changed_files(self, branch: str) -> list[SvnChangedFile]:
        """Return the fixture Changed Files recorded for the requested branch."""
        self._answer("changed_files")
        return list(self.branches.get(branch, ()))

    def repository_link(self, path: str) -> str:
        """Build a repository link using the fake's configured link base."""
        return f"{self.link_base}/{quote(path)}"

    def commit_files(
        self, folder: str, files: Mapping[str, bytes], message: str
    ) -> str:
        """Record an atomic synthetic revision or simulate a commit failure."""
        check_commit_paths(folder, files)
        self._answer("commit_files")
        self.head_revision += 1
        revision = str(self.head_revision)
        self.commits.append(FakeCommit(folder, dict(files), message, revision))
        return revision

    def read_file(self, path: str, revision: int) -> bytes | None:
        """Answers from ``commits``: the file as the latest commit at or before
        ``revision`` left it."""
        self._answer("read_file")
        for commit in reversed(self.commits):
            if int(commit.revision) > revision:
                continue
            for name, content in commit.files.items():
                if f"{commit.folder}/{name}" == path:
                    return content
        return None
