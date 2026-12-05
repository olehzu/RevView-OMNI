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
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from urllib.parse import quote

from app.integration.common import IntegrationUnavailable, contains_ticket_key
from app.integration.svn import SvnChangedFile

PLATFORMS = ("shared", "alpha", "beta")
CATEGORIES = ("code", "tools", "tests")
DEFAULT_BRANCH_ROOT = "{category}/{platform}/branches"

# svn reports a path that does not exist with one of these codes.
_NOT_FOUND = ("E160013", "W160013", "E170000", "E200009")


class _NotFound(Exception):
    pass


@dataclass(frozen=True)
class SvnSettings:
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
    def __init__(self, settings: SvnSettings) -> None:
        self._s = settings

    def _roots(self) -> list[str]:
        return [
            self._s.branch_root.format(category=c, platform=p)
            for c in CATEGORIES
            for p in PLATFORMS
        ]

    def _url(self, path: str) -> str:
        return f"{self._s.url}/{quote(path)}"

    def _svn(self, *args: str) -> str:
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
