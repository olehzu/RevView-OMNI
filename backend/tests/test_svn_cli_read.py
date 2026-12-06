"""The CLI adapter's ``read_file``, with ``svn`` replaced (design/cls.md, step 5).

These run everywhere; the real read is in ``test_svn_cli_sandbox.py``.
"""

import subprocess
from collections.abc import Sequence
from typing import Any

import pytest

from app.integration import svn_cli
from app.integration.common import IntegrationUnavailable
from app.integration.svn_cli import CliSvnAdapter, SvnSettings

URL = "https://svn.example.invalid/repo"
# Not valid UTF-8, as an .xlsx is not: decoding it would fail or corrupt it.
XLSX = b"PK\x03\x04\xff\xfe\x00\x80binary"


def _replace_svn(
    monkeypatch: pytest.MonkeyPatch, code: int, out: bytes, err: bytes = b""
) -> list[tuple[list[str], dict[str, Any]]]:
    """Replace the SVN subprocess with a fixture response and capture its arguments."""
    seen: list[tuple[list[str], dict[str, Any]]] = []

    def run(
        command: Sequence[str], **kwargs: Any
    ) -> subprocess.CompletedProcess[bytes]:
        """Simulate the SVN subprocess outcome for the file read."""
        seen.append((list(command), kwargs))
        return subprocess.CompletedProcess(command, code, out, err)

    monkeypatch.setattr(svn_cli.subprocess, "run", run)
    return seen


def _read(**settings: Any) -> bytes | None:
    """Read a fixture path at its configured SVN Revision."""
    adapter = CliSvnAdapter(SvnSettings(url=URL, **settings))
    return adapter.read_file("reviews/SYN-1/SYN-1 Review Checklist.xlsx", 2041)


def test_the_output_is_returned_as_bytes_untouched(monkeypatch: pytest.MonkeyPatch):
    """Verify that the output is returned as bytes untouched."""
    seen = _replace_svn(monkeypatch, 0, XLSX)

    assert _read() == XLSX
    command, kwargs = seen[0]
    assert command[:4] == [
        "svn",
        "cat",
        "-r",
        "2041",
    ]
    assert command[4] == f"{URL}/reviews/SYN-1/SYN-1%20Review%20Checklist.xlsx@2041"
    assert not kwargs.get("text") and "encoding" not in kwargs


@pytest.mark.parametrize("code", ["E160013", "W160013", "E200009", "E160006"])
def test_not_found_and_no_such_revision_return_none(
    monkeypatch: pytest.MonkeyPatch, code: str
):
    """Return None for an absent file or SVN Revision."""
    _replace_svn(monkeypatch, 1, b"", f"svn: {code}: gone\n".encode())

    assert _read() is None


def test_any_other_failure_is_unavailable_even_with_undecodable_stderr(
    monkeypatch: pytest.MonkeyPatch,
):
    """Verify that any other failure is unavailable even with undecodable stderr."""
    _replace_svn(monkeypatch, 1, b"", b"svn: E730061: \xff\xfe Can't connect\n")

    with pytest.raises(IntegrationUnavailable):
        _read()


def test_an_unusable_repository_url_is_unavailable_not_a_missing_file(
    monkeypatch: pytest.MonkeyPatch,
):
    """E170000 from ``svn cat`` is a configuration fault (section 8.2.1)."""
    _replace_svn(monkeypatch, 1, b"", b"svn: E170000: Unrecognized URL scheme\n")

    with pytest.raises(IntegrationUnavailable):
        _read()


def test_a_timeout_is_unavailable(monkeypatch: pytest.MonkeyPatch):
    """Verify that a timeout is unavailable."""

    def run(command: Sequence[str], **_: Any) -> subprocess.CompletedProcess[bytes]:
        """Simulate the SVN subprocess outcome for the file read."""
        raise subprocess.TimeoutExpired(command, 30)

    monkeypatch.setattr(svn_cli.subprocess, "run", run)

    with pytest.raises(IntegrationUnavailable):
        _read()


def test_the_password_goes_on_stdin_as_bytes_never_on_the_command_line(
    monkeypatch: pytest.MonkeyPatch,
):
    """Pass the read password to SVN as bytes over standard input."""
    seen = _replace_svn(monkeypatch, 0, XLSX)

    _read(username="u", password="pw")

    command, kwargs = seen[0]
    assert "pw" not in command
    assert "--password-from-stdin" in command
    assert "--non-interactive" in command and "--no-auth-cache" in command
    assert kwargs["input"] == b"pw"
