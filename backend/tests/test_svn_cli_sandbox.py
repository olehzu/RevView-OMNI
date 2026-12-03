"""The CLI SVN adapter against a freshly created local sandbox (section 8.2.10).

Skipped where Subversion is not installed, so CI and teammates are unaffected.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from app.integration.common import IntegrationUnavailable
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
    repo = tmp_path_factory.mktemp("svn") / "repo"
    subprocess.run(
        [sys.executable, str(CREATE_REPO), "--path", str(repo)],
        check=True,
        capture_output=True,
    )
    url = "file:///" + repo.resolve().as_posix().lstrip("/")
    return CliSvnAdapter(SvnSettings(url=url))


def test_finds_the_branch_for_a_ticket_but_not_the_decoy(adapter: CliSvnAdapter):
    assert adapter.find_branches("TKT-1001") == ["TKT-1001-timer-fix"]
    assert adapter.find_branches("TKT-1004") == [
        "TKT-1004-attempt-1",
        "TKT-1004-attempt-2",
    ]
    assert adapter.find_branches("TKT-1003") == []


def test_lists_the_changed_files_with_revisions_and_diffs(adapter: CliSvnAdapter):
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


def test_an_unreachable_repository_is_unavailable():
    missing = CliSvnAdapter(
        SvnSettings(url="svn://127.0.0.1:1/none", timeout_seconds=5)
    )

    with pytest.raises(IntegrationUnavailable):
        missing.find_branches("TKT-1001")


def test_the_cli_adapter_needs_a_url(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("REVVIEW_SVN_ADAPTER", "cli")
    monkeypatch.delenv("REVVIEW_SVN_URL", raising=False)

    with pytest.raises(ValueError):
        settings_from_environment()
