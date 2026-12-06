"""The CLI SVN adapter against a freshly created local sandbox (section 8.2.10).

Skipped where Subversion is not installed, so CI and teammates are unaffected.
"""

import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from app.integration.common import IntegrationRefused, IntegrationUnavailable
from app.integration.svn_cli import (
    CliSvnAdapter,
    SvnSettings,
    settings_from_environment,
)

pytestmark = pytest.mark.skipif(
    any(shutil.which(t) is None for t in ("svn", "svnadmin", "svnmucc")),
    reason="Subversion command-line tools are not installed",
)

CREATE_REPO = Path(__file__).resolve().parents[2] / "sandbox" / "svn" / "create_repo.py"


@pytest.fixture(scope="module")
def adapter(tmp_path_factory: pytest.TempPathFactory) -> CliSvnAdapter:
    """Create an isolated local SVN repository and return its configured adapter."""
    repo = tmp_path_factory.mktemp("svn") / "repo"
    subprocess.run(
        [sys.executable, str(CREATE_REPO), "--path", str(repo)],
        check=True,
        capture_output=True,
    )
    url = "file:///" + repo.resolve().as_posix().lstrip("/")
    return CliSvnAdapter(SvnSettings(url=url))


def test_finds_the_branch_for_a_ticket_but_not_the_decoy(adapter: CliSvnAdapter):
    """Find matching SVN Branches and exclude a longer Jira Ticket key."""
    assert adapter.find_branches("TKT-1001") == ["TKT-1001-timer-fix"]
    assert adapter.find_branches("TKT-1004") == [
        "TKT-1004-attempt-1",
        "TKT-1004-attempt-2",
    ]
    assert adapter.find_branches("TKT-1003") == []


def test_lists_the_changed_files_with_revisions_and_diffs(adapter: CliSvnAdapter):
    """Check the sandbox branch files, Revisions, authors, and Diff text."""
    files = adapter.changed_files("TKT-1001-timer-fix")

    assert [f.path for f in files] == [
        "code/alpha/branches/TKT-1001-timer-fix/src/scheduler.c",
        "code/alpha/branches/TKT-1001-timer-fix/src/scheduler.h",
        "tests/alpha/branches/TKT-1001-timer-fix/test_scheduler.c",
        "tools/shared/branches/TKT-1001-timer-fix/src/timer.py",
    ]
    assert all(f.revision and f.revision.isdigit() for f in files)
    assert {f.last_author for f in files} == {"j.rivera"}
    timer = files[-1]
    assert "-SYNTHETIC_TIMEOUT = 10" in timer.diff
    assert "+SYNTHETIC_TIMEOUT = 20" in timer.diff
    assert timer.repository_link.endswith(f"?p={timer.revision}")


def _svn(*args: str) -> str:
    """Run a read-only SVN command against the test repository and return stdout."""
    return subprocess.run(
        ["svn", *args, "--non-interactive"],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout


def test_commit_puts_every_file_in_one_new_folder_in_one_revision(
    adapter: CliSvnAdapter,
):
    """SI-svn-write: reviews/ and reviews/<ticket>/ are created; one Revision."""
    files = {"TKT-1001 Review Checklist.xlsx": b"x1", "TKT-1001-alpha-code.diff": b"d1"}

    revision = adapter.commit_files("reviews/TKT-1001", files, "Export review r for t")

    listing = ET.fromstring(
        _svn("list", "--xml", adapter.repository_link("reviews/TKT-1001"))
    )
    entries = {
        entry.findtext("name"): entry.find("commit").get("revision")  # type: ignore[union-attr]
        for entry in listing.iter("entry")
    }
    assert entries == {name: revision for name in files}
    checklist = adapter.repository_link(
        "reviews/TKT-1001/TKT-1001 Review Checklist.xlsx"
    )
    assert _svn("cat", checklist) == "x1"


def test_a_repeat_commit_replaces_the_files_in_the_next_revision(
    adapter: CliSvnAdapter,
):
    """OI-64: the same names are replaced, not refused."""
    folder = "reviews/TKT-1002"
    first = adapter.commit_files(folder, {"a.diff": b"one"}, "first")

    second = adapter.commit_files(folder, {"a.diff": b"two"}, "second")

    assert int(second) == int(first) + 1
    assert _svn("cat", adapter.repository_link(f"{folder}/a.diff")) == "two"


def test_a_locked_file_is_refused_and_nothing_is_committed(adapter: CliSvnAdapter):
    """Verify that a locked file is refused and nothing is committed."""
    folder = "reviews/TKT-1004"
    before = adapter.commit_files(folder, {"a.diff": b"one"}, "first")
    _svn("lock", "-m", "held", adapter.repository_link(f"{folder}/a.diff"))

    with pytest.raises(IntegrationRefused):
        adapter.commit_files(folder, {"a.diff": b"two", "b.diff": b"new"}, "second")

    assert _svn("cat", adapter.repository_link(f"{folder}/a.diff")) == "one"
    assert (
        _svn(
            "info",
            "--show-item",
            "last-changed-revision",
            adapter.repository_link(folder),
        ).strip()
        == before
    )


def test_read_file_returns_the_committed_bytes_at_that_revision(
    adapter: CliSvnAdapter,
):
    """Step 5: what the Author opens is exactly what was committed (POST-1)."""
    folder = "reviews/TKT-1005"
    name = "TKT-1005 Review Checklist.xlsx"
    content = b"PK\x03\x04\xff\xfe\x00\r\n\x80 not text"
    first = int(adapter.commit_files(folder, {name: content}, "first"))
    second = int(adapter.commit_files(folder, {name: b"later"}, "second"))

    assert adapter.read_file(f"{folder}/{name}", first) == content
    assert adapter.read_file(f"{folder}/{name}", second) == b"later"


def test_read_file_of_a_missing_path_or_revision_returns_none(adapter: CliSvnAdapter):
    """Verify that read file of a missing path or revision returns None."""
    folder = "reviews/TKT-1006"
    revision = int(adapter.commit_files(folder, {"a.diff": b"x"}, "m"))

    assert adapter.read_file(f"{folder}/b.diff", revision) is None
    assert adapter.read_file(f"{folder}/a.diff", revision - 1) is None
    assert adapter.read_file(f"{folder}/a.diff", revision + 1000) is None
    assert adapter.read_file(f"{folder}/a.diff", 2**31 - 1) is None


def test_list_files_lists_a_folders_files_and_nothing_for_a_missing_one(
    adapter: CliSvnAdapter,
):
    """Closure's listing against real SVN (design/cls.md, stale Diffs)."""
    folder = "reviews/TKT-1007"
    assert adapter.list_files(folder) == []
    adapter.commit_files(folder, {"b.diff": b"1", "a Checklist.xlsx": b"2"}, "m")

    assert adapter.list_files(folder) == ["a Checklist.xlsx", "b.diff"]


def test_a_removal_deletes_only_the_named_files_in_the_same_revision(
    adapter: CliSvnAdapter,
):
    """Close, stale Diffs: one Revision removes the stale Diff and writes the rest."""
    folder = "reviews/TKT-1008"
    adapter.commit_files(
        folder,
        {
            "TKT-1008-beta-tests.diff": b"old",
            "TKT-1008-notes-v2.diff": b"n",
            "notes.txt": b"t",
        },
        "earlier",
    )

    revision = adapter.commit_files(
        folder,
        {"TKT-1008-alpha-code.diff": b"new"},
        "close",
        ["TKT-1008-beta-tests.diff"],
    )

    assert adapter.list_files(folder) == [
        "TKT-1008-alpha-code.diff",
        "TKT-1008-notes-v2.diff",
        "notes.txt",
    ]
    assert (
        adapter.read_file(f"{folder}/TKT-1008-beta-tests.diff", int(revision)) is None
    )
    assert (
        adapter.read_file(f"{folder}/TKT-1008-beta-tests.diff", int(revision) - 1)
        == b"old"
    )


def test_removing_a_file_no_longer_there_fails_and_commits_nothing(
    adapter: CliSvnAdapter,
):
    """The folder changed between the listing and the commit: 4a, nothing written."""
    folder = "reviews/TKT-1009"
    before = adapter.commit_files(folder, {"a.diff": b"one"}, "first")

    with pytest.raises(IntegrationUnavailable):
        adapter.commit_files(folder, {"a.diff": b"two"}, "second", ["gone.diff"])

    assert adapter.list_files(folder) == ["a.diff"]
    assert (
        _svn(
            "info",
            "--show-item",
            "last-changed-revision",
            adapter.repository_link(folder),
        ).strip()
        == before
    )


def test_an_unreachable_repository_is_unavailable():
    """Verify that an unreachable repository is unavailable."""
    missing = CliSvnAdapter(
        SvnSettings(url="svn://127.0.0.1:1/none", timeout_seconds=5)
    )

    with pytest.raises(IntegrationUnavailable):
        missing.find_branches("TKT-1001")


def test_the_cli_adapter_needs_a_url(monkeypatch: pytest.MonkeyPatch):
    """Verify that the CLI adapter needs a URL."""
    monkeypatch.setenv("REVVIEW_SVN_ADAPTER", "cli")
    monkeypatch.delenv("REVVIEW_SVN_URL", raising=False)

    with pytest.raises(ValueError):
        settings_from_environment()
