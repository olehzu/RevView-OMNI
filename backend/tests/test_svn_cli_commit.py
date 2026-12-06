"""The CLI adapter's commit outcome, with ``svnmucc`` replaced (design/cls.md, 4a1, 4a2).

These run everywhere; the real commit is in ``test_svn_cli_sandbox.py``.
"""

import subprocess
from collections.abc import Sequence
from typing import Any

import pytest

from app.integration import svn_cli
from app.integration.common import IntegrationRefused, IntegrationUnavailable
from app.integration.svn_cli import CliSvnAdapter, SvnSettings


def _adapter(
    monkeypatch: pytest.MonkeyPatch, mucc_code: int, mucc_out: str, mucc_err: str = ""
) -> list[list[str]]:
    """Every ``svn`` call succeeds; ``svnmucc`` answers as given. Returns the commands."""
    commands: list[list[str]] = []

    def run(command: Sequence[str], **_: Any) -> subprocess.CompletedProcess[str]:
        """Capture the SVN subprocess invocation and return the scenario's result."""
        commands.append(list(command))
        if command[0] == "svnmucc":
            return subprocess.CompletedProcess(command, mucc_code, mucc_out, mucc_err)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(svn_cli.subprocess, "run", run)
    return commands


def _commit() -> str:
    """Commit fixture files to the configured export folder."""
    adapter = CliSvnAdapter(SvnSettings(url="https://svn.example.invalid/repo"))
    return adapter.commit_files("reviews/SYN-1", {"a.diff": b"x"}, "m")


def test_confirmed_commit_returns_the_revision(monkeypatch: pytest.MonkeyPatch):
    """Verify that confirmed commit returns the revision."""
    _adapter(monkeypatch, 0, "r2041 committed by synth at 2026-12-04T10:00:00Z\n")

    assert _commit() == "2041"


def test_zero_exit_without_a_committed_line_is_never_success(
    monkeypatch: pytest.MonkeyPatch,
):
    """4a2: success only after SVN confirms the commit."""
    _adapter(monkeypatch, 0, "")

    with pytest.raises(IntegrationUnavailable):
        _commit()


@pytest.mark.parametrize("code", ["E160037", "E170001", "E175013"])
def test_a_refusal_raises_refused(monkeypatch: pytest.MonkeyPatch, code: str):
    """Translate SVN authentication and lock refusals to IntegrationRefused."""
    _adapter(monkeypatch, 1, "", f"svnmucc: {code}: refused\n")

    with pytest.raises(IntegrationRefused):
        _commit()


def test_any_other_failure_is_unavailable(monkeypatch: pytest.MonkeyPatch):
    """Verify that any other failure is unavailable."""
    _adapter(monkeypatch, 1, "", "svnmucc: E730061: Can't connect to host\n")

    with pytest.raises(IntegrationUnavailable):
        _commit()


def test_a_timeout_is_unavailable(monkeypatch: pytest.MonkeyPatch):
    """Verify that a timeout is unavailable."""

    def run(command: Sequence[str], **_: Any) -> subprocess.CompletedProcess[str]:
        """Capture the SVN subprocess invocation and return the scenario's result."""
        if command[0] == "svnmucc":
            raise subprocess.TimeoutExpired(command, 30)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(svn_cli.subprocess, "run", run)

    with pytest.raises(IntegrationUnavailable):
        _commit()


def test_the_password_goes_on_stdin_never_on_the_command_line(
    monkeypatch: pytest.MonkeyPatch,
):
    """Pass the commit password over standard input."""
    seen: list[tuple[list[str], str | None]] = []

    def run(
        command: Sequence[str], input: str | None = None, **_: Any
    ) -> subprocess.CompletedProcess[str]:
        """Capture the SVN subprocess invocation and return the scenario's result."""
        seen.append((list(command), input))
        out = "r7 committed\n" if command[0] == "svnmucc" else ""
        return subprocess.CompletedProcess(command, 0, out, "")

    monkeypatch.setattr(svn_cli.subprocess, "run", run)
    adapter = CliSvnAdapter(
        SvnSettings(url="https://svn.example.invalid/repo", username="u", password="pw")
    )

    adapter.commit_files("reviews/SYN-1", {"a.diff": b"x"}, "m")

    mucc = [(c, i) for c, i in seen if c[0] == "svnmucc"]
    assert len(mucc) == 1
    command, stdin = mucc[0]
    assert "pw" not in command
    assert "--password-from-stdin" in command
    assert stdin == "pw"


def test_an_existing_folder_is_not_created_again(monkeypatch: pytest.MonkeyPatch):
    """Verify that an existing folder is not created again."""
    commands = _adapter(monkeypatch, 0, "r9 committed\n")

    _commit()

    mucc = next(c for c in commands if c[0] == "svnmucc")
    assert "mkdir" not in mucc


def test_the_temporary_files_are_removed_after_the_commit(
    monkeypatch: pytest.MonkeyPatch,
):
    """Verify that the temporary files are removed after the commit."""
    commands = _adapter(monkeypatch, 0, "r9 committed\n")

    _commit()

    mucc = next(c for c in commands if c[0] == "svnmucc")
    source = mucc[mucc.index("put") + 1]
    assert not svn_cli.Path(source).exists()


def test_a_removal_is_an_rm_in_the_same_svnmucc_call(monkeypatch: pytest.MonkeyPatch):
    """Closure's stale Diffs go in the one commit, before the puts."""
    commands = _adapter(monkeypatch, 0, "r9 committed\n")
    adapter = CliSvnAdapter(SvnSettings(url="https://svn.example.invalid/repo"))

    adapter.commit_files(
        "reviews/SYN-1", {"a.diff": b"x"}, "m", ["SYN-1-beta-tests.diff"]
    )

    mucc = [c for c in commands if c[0] == "svnmucc"]
    assert len(mucc) == 1
    rm = mucc[0].index("rm")
    assert mucc[0][rm + 1] == "reviews/SYN-1/SYN-1-beta-tests.diff"
    assert rm < mucc[0].index("put")


def test_list_files_keeps_files_and_drops_sub_folders(monkeypatch: pytest.MonkeyPatch):
    """``svn list`` marks a folder with a trailing slash; only files are listed."""

    def run(command: Sequence[str], **_: Any) -> subprocess.CompletedProcess[str]:
        """Answer ``svn list`` with two files and a sub-folder."""
        return subprocess.CompletedProcess(command, 0, "b.diff\nold/\na.xlsx\n", "")

    monkeypatch.setattr(svn_cli.subprocess, "run", run)
    adapter = CliSvnAdapter(SvnSettings(url="https://svn.example.invalid/repo"))

    assert adapter.list_files("reviews/SYN-1") == ["a.xlsx", "b.diff"]


@pytest.mark.parametrize(
    ("stderr", "expected"),
    [("svn: E160013: path not found\n", []), ("svn: E730061: no host\n", None)],
)
def test_list_files_of_a_missing_folder_is_empty_and_an_outage_unavailable(
    monkeypatch: pytest.MonkeyPatch, stderr: str, expected: list[str] | None
):
    """A missing folder lists nothing; anything else is unavailable (8.2.1)."""

    def run(command: Sequence[str], **_: Any) -> subprocess.CompletedProcess[str]:
        """Fail ``svn list`` with the scenario's error."""
        return subprocess.CompletedProcess(command, 1, "", stderr)

    monkeypatch.setattr(svn_cli.subprocess, "run", run)
    adapter = CliSvnAdapter(SvnSettings(url="https://svn.example.invalid/repo"))

    if expected is None:
        with pytest.raises(IntegrationUnavailable):
            adapter.list_files("reviews/SYN-1")
    else:
        assert adapter.list_files("reviews/SYN-1") == expected
