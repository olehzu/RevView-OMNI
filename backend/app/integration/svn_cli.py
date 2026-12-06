"""An SVN adapter that runs the ``svn`` command-line client (demo, not yet designed).

It implements ``SvnAdapter`` (``app/integration/svn.py``) against any repository the
``svn`` client can reach, so the sandbox and a company server differ only in settings:

    REVVIEW_SVN_ADAPTER      "cli" to use this adapter; anything else keeps the fake
    REVVIEW_SVN_URL          repository root: file:///…, svn://…, or https://…
    REVVIEW_SVN_USERNAME     optional
    REVVIEW_SVN_PASSWORD     optional; passed on stdin, never on the command line
    REVVIEW_SVN_LINK_BASE    optional web address for repository links; defaults to the URL
    REVVIEW_SVN_BRANCH_ROOT  optional; where branches live, default
                             "{category}/{platform}/branches"

Credentials are read from the environment only and never logged or committed
(section 8.2.6). Any failure to reach SVN raises ``IntegrationUnavailable("SVN")``
(section 8.2.1); a branch root that does not exist is simply empty.
"""

import os
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from app.integration.common import (
    IntegrationRefused,
    IntegrationUnavailable,
    contains_ticket_key,
)
from app.integration.svn import SvnChangedFile, check_commit_paths

PLATFORMS = ("shared", "alpha", "beta")
CATEGORIES = ("code", "tools", "tests")
DEFAULT_BRANCH_ROOT = "{category}/{platform}/branches"

# svn reports a path that does not exist with one of these codes.
_NOT_FOUND = ("E160013", "W160013", "E170000", "E200009")

# What ``read_file`` treats as not found (design/cls.md, section 8.2.1). Observed by the
# sandbox contract test with svn 1.14: a missing path gives W160013 and E200009, a
# Revision above the head E160006 ("No such revision"), so a bad Revision is not an
# outage. E170000 is left out: for ``svn cat`` it means an unusable repository URL, a
# configuration fault that must be reported as unavailable, never as a missing file.
_READ_NOT_FOUND = ("E160013", "W160013", "E200009", "E160006")

# svnmucc refused the write although SVN answered (design/cls.md, extension 4a1).
# E160037, a locked file, is observed by the sandbox contract test. E170001
# (authorization failed, svn://) and E175013 (access forbidden, http(s)://) are
# Subversion's documented codes for a read-only account; a file:// sandbox cannot
# produce them, so they are not observed yet.
_REFUSED = ("E160037", "E170001", "E175013")

# svnmucc's confirmation of a commit, for example "r2041 committed by … at …".
_COMMITTED = re.compile(r"^r(\d+) committed\b", re.MULTILINE)


class _NotFound(Exception):
    """Represent a missing repository path reported by the SVN CLI."""


@dataclass(frozen=True)
class SvnSettings:
    """Configure the repository connection, branch-root template, and command timeout."""

    url: str
    username: str | None = None
    password: str | None = None
    link_base: str | None = None
    branch_root: str = DEFAULT_BRANCH_ROOT
    timeout_seconds: float = 30.0


def settings_from_environment() -> SvnSettings | None:
    """The CLI adapter's settings, or ``None`` when the fake is selected.

    Raises ``ValueError`` at startup when the CLI adapter is selected without a URL,
    so a missing setting fails loudly (section 8.2.6).
    """
    if os.environ.get("REVVIEW_SVN_ADAPTER", "fake").strip().lower() != "cli":
        return None
    url = os.environ.get("REVVIEW_SVN_URL", "").strip().rstrip("/")
    if not url:
        raise ValueError("REVVIEW_SVN_ADAPTER=cli needs REVVIEW_SVN_URL")
    return SvnSettings(
        url=url,
        username=os.environ.get("REVVIEW_SVN_USERNAME") or None,
        password=os.environ.get("REVVIEW_SVN_PASSWORD") or None,
        link_base=(os.environ.get("REVVIEW_SVN_LINK_BASE") or "").rstrip("/") or None,
        branch_root=os.environ.get("REVVIEW_SVN_BRANCH_ROOT") or DEFAULT_BRANCH_ROOT,
    )


class CliSvnAdapter:
    """Read SVN evidence and publish artifact commits through the sandbox CLI."""

    def __init__(self, settings: SvnSettings) -> None:
        """Use the supplied sandbox settings for SVN operations."""
        self._s = settings

    def _roots(self) -> list[str]:
        """Expand the branch-root template for every Category and Platform."""
        return [
            self._s.branch_root.format(category=c, platform=p)
            for c in CATEGORIES
            for p in PLATFORMS
        ]

    def _url(self, path: str) -> str:
        """Build the SVN command URL for a repository-relative path."""
        return f"{self._s.url}/{quote(path)}"

    def _svn(self, *args: str) -> str:
        """Run a noninteractive SVN command and distinguish absent paths from outages."""
        command = ["svn", *args, "--non-interactive", "--no-auth-cache"]
        stdin = None
        if self._s.username:
            command += ["--username", self._s.username]
        if self._s.password:
            command.append("--password-from-stdin")
            stdin = self._s.password
        try:
            done = subprocess.run(
                command,
                input=stdin,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=self._s.timeout_seconds,
                check=False,  # the return code is checked below, to tell "not found" apart
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise IntegrationUnavailable("SVN") from error
        if done.returncode != 0:
            if any(code in done.stderr for code in _NOT_FOUND):
                raise _NotFound()
            raise IntegrationUnavailable("SVN")
        return done.stdout

    def find_branches(self, ticket_key: str) -> list[str]:
        """Names of the SVN Branches, in any branch root, whose name contains the key."""
        names: set[str] = set()
        for root in self._roots():
            try:
                listing = self._svn("list", self._url(root))
            except _NotFound:
                continue
            for line in listing.splitlines():
                name = line.strip().rstrip("/")
                if line.strip().endswith("/") and contains_ticket_key(name, ticket_key):
                    names.add(name)
        return sorted(names)

    def changed_files(self, branch: str) -> list[SvnChangedFile]:
        """Files changed on the branch since it was copied, in every branch root."""
        files: list[SvnChangedFile] = []
        for root in self._roots():
            prefix = f"/{root}/{branch}/"
            try:
                log = self._svn(
                    "log",
                    "--xml",
                    "-v",
                    "--stop-on-copy",
                    self._url(f"{root}/{branch}"),
                )
            except _NotFound:
                continue
            entries = ET.fromstring(log).findall("logentry")
            if not entries:
                continue
            copied_at = min(int(e.get("revision", "0")) for e in entries)
            latest: dict[str, int] = {}
            authors: dict[int, str | None] = {}
            for entry in entries:
                revision = int(entry.get("revision", "0"))
                authors[revision] = (entry.findtext("author") or "").strip() or None
                for path in entry.iter("path"):
                    name = path.text or ""
                    if (
                        path.get("kind") == "file"
                        and path.get("action") in ("A", "M")
                        and name.startswith(prefix)
                        and revision > copied_at
                    ):
                        latest[name] = max(latest.get(name, 0), revision)
            for name, revision in latest.items():
                repo_path = name.lstrip("/")
                diff = self._svn(
                    "diff", "-r", f"{copied_at}:{revision}", self._url(repo_path)
                )
                base = self._s.link_base or self._s.url
                files.append(
                    SvnChangedFile(
                        path=repo_path,
                        revision=str(revision),
                        repository_link=f"{base}/{quote(repo_path)}?p={revision}",
                        diff=diff,
                        last_author=authors.get(revision),
                    )
                )
        return sorted(files, key=lambda f: f.path)

    def repository_link(self, path: str) -> str:
        """The link to ``path``, as Changed File links are built but with no Revision."""
        base = self._s.link_base or self._s.url
        return f"{base}/{quote(path)}"

    def read_file(self, path: str, revision: int) -> bytes | None:
        """``svn cat`` of ``path`` at ``revision``, its output returned untouched."""
        url = f"{self._url(path)}@{revision}"
        return self._svn_bytes("cat", "-r", str(revision), url)

    def _svn_bytes(self, *args: str) -> bytes | None:
        """Like ``_svn``, but stdout is bytes, never decoded, so an ``.xlsx`` or
        ``.docx`` comes back as committed (POST-1). Only stderr is decoded, to match
        error codes. ``None`` when the path or Revision does not exist."""
        command = ["svn", *args, "--non-interactive", "--no-auth-cache"]
        stdin = None
        if self._s.username:
            command += ["--username", self._s.username]
        if self._s.password:
            command.append("--password-from-stdin")
            stdin = self._s.password.encode("utf-8")
        try:
            done = subprocess.run(
                command,
                input=stdin,
                capture_output=True,
                timeout=self._s.timeout_seconds,
                check=False,  # the return code is checked below
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise IntegrationUnavailable("SVN") from error
        if done.returncode != 0:
            stderr = done.stderr.decode("utf-8", errors="replace")
            if any(code in stderr for code in _READ_NOT_FOUND):
                return None
            raise IntegrationUnavailable("SVN")
        content: bytes = done.stdout
        return content

    def _exists(self, path: str) -> bool:
        """Check for a repository path while propagating SVN outages."""
        try:
            self._svn("info", self._url(path))
        except _NotFound:
            return False
        return True

    def list_files(self, folder: str) -> list[str]:
        """``svn list`` of ``folder``: its file names, sorted, without sub-folders
        (which ``svn list`` marks with a trailing ``/``); empty when it does not exist."""
        try:
            output = self._svn("list", self._url(folder))
        except _NotFound:
            return []
        return sorted(
            line for line in output.splitlines() if line and not line.endswith("/")
        )

    def commit_files(
        self,
        folder: str,
        files: Mapping[str, bytes],
        message: str,
        remove: Collection[str] = (),
    ) -> str:
        """One ``svnmucc`` commit: create the missing folders, remove each name in
        ``remove``, then put every file.

        ``svnmucc put`` reads each file's content from a file, so the files are written
        to a private temporary folder for the one call and deleted afterwards
        (design/cls.md, Implementation rules).
        """
        check_commit_paths(folder, [*files, *remove])
        segments = folder.split("/")
        parents = ["/".join(segments[: i + 1]) for i in range(len(segments))]
        missing: list[str] = []
        for parent in parents:
            if missing or not self._exists(parent):
                missing.append(parent)  # every folder below a missing one is missing

        with tempfile.TemporaryDirectory(prefix="revview-export-") as scratch:
            actions: list[str] = []
            for parent in missing:
                actions += ["mkdir", parent]
            for name in remove:
                actions += ["rm", f"{folder}/{name}"]
            for index, (name, content) in enumerate(files.items()):
                source = Path(scratch) / str(index)
                source.write_bytes(content)
                actions += ["put", str(source), f"{folder}/{name}"]
            output = self._svnmucc("-m", message, *actions)

        confirmed = _COMMITTED.search(output)
        if confirmed is None:
            raise IntegrationUnavailable(
                "SVN"
            )  # never success without confirmation (4a2)
        return confirmed.group(1)

    def _svnmucc(self, *args: str) -> str:
        """Run ``svnmucc`` with paths relative to the repository root; its stdout."""
        command = ["svnmucc", "-U", self._s.url, *args]
        command += ["--non-interactive", "--no-auth-cache"]
        stdin = None
        if self._s.username:
            command += ["--username", self._s.username]
        if self._s.password:
            command.append("--password-from-stdin")
            stdin = self._s.password
        try:
            done = subprocess.run(
                command,
                input=stdin,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=self._s.timeout_seconds,
                check=False,  # the return code is checked below
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise IntegrationUnavailable("SVN") from error
        if done.returncode != 0:
            if any(code in done.stderr for code in _REFUSED):
                raise IntegrationRefused("SVN")
            raise IntegrationUnavailable("SVN")
        return done.stdout
