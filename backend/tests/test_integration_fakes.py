"""The Integration Gateway's adapter interfaces and their Synthetic Data fakes."""

from datetime import UTC, datetime

import pytest

from app.integration.common import (
    IntegrationRefused,
    IntegrationUnavailable,
    contains_ticket_key,
)
from app.integration.jenkins import FakeJenkinsAdapter, JenkinsAdapter, JenkinsBuild
from app.integration.svn import FakeSvnAdapter, SvnChangedFile, check_commit_paths


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("SYN-1-timer-fix", True),
        ("SYN-1", True),
        ("fix-SYN-1", True),
        ("SYN-10-cleanup", False),
        ("syn-1-timer-fix", False),
        ("ASYN-1-refactor", False),
        ("7SYN-1-refactor", False),
        ("fix_SYN-1", True),
        ("SYN-2-other", False),
    ],
)
def test_ticket_key_match_is_case_sensitive_and_not_followed_by_a_digit(
    text: str, expected: bool
):
    """Verify that ticket key match is case-sensitive and not followed by a digit."""
    assert contains_ticket_key(text, "SYN-1") is expected


def _file(path: str) -> SvnChangedFile:
    """Build synthetic SVN Changed File evidence for the requested path."""
    return SvnChangedFile(path=path, revision="1", repository_link="link", diff="d")


def test_svn_fake_finds_only_branches_matching_the_ticket_key():
    """Verify that SVN fake finds only branches matching the ticket key."""
    svn = FakeSvnAdapter(
        branches={
            "SYN-1-timer-fix": [],
            "SYN-10-cleanup": [],
            "ASYN-1-refactor": [],
            "OTHER-2": [],
        }
    )

    assert svn.find_branches("SYN-1") == ["SYN-1-timer-fix"]


def test_svn_fake_returns_the_branch_files():
    """Verify that SVN fake returns the branch files."""
    files = [_file("tools/shared/branches/SYN-1-timer-fix/src/timer.py")]
    svn = FakeSvnAdapter(branches={"SYN-1-timer-fix": files})

    assert svn.changed_files("SYN-1-timer-fix") == files
    assert svn.calls == ["changed_files"]


@pytest.mark.parametrize("method", ["find_branches", "changed_files"])
def test_svn_fake_outage_raises_unavailable_naming_svn(method: str):
    """Verify that SVN fake outage raises unavailable naming SVN."""
    call = getattr(FakeSvnAdapter(branches={}, fail_on={method}), method)

    with pytest.raises(IntegrationUnavailable) as raised:
        call("SYN-1")

    assert raised.value.source == "SVN"


def test_svn_fake_records_each_commit_with_a_new_revision():
    """Verify that SVN fake records each commit with a new revision."""
    svn = FakeSvnAdapter(branches={})
    files = {"a.xlsx": b"x", "b.diff": b"y"}

    first = svn.commit_files("reviews/SYN-1", files, "Export review rev-1 for SYN-1")
    second = svn.commit_files("reviews/SYN-1", files, "again")

    assert int(second) == int(first) + 1
    assert [c.revision for c in svn.commits] == [first, second]
    assert svn.commits[0].folder == "reviews/SYN-1"
    assert list(svn.commits[0].files) == ["a.xlsx", "b.diff"]


def test_svn_fake_refusal_raises_refused_and_commits_nothing():
    """Verify that SVN fake refusal raises refused and commits nothing."""
    svn = FakeSvnAdapter(branches={}, refuse_on={"commit_files"})

    with pytest.raises(IntegrationRefused) as raised:
        svn.commit_files("reviews/SYN-1", {"a.diff": b""}, "m")

    assert raised.value.source == "SVN"
    assert svn.commits == []


def test_svn_fake_outage_on_commit_commits_nothing():
    """Verify that SVN fake outage on commit commits nothing."""
    svn = FakeSvnAdapter(branches={}, fail_on={"commit_files"})

    with pytest.raises(IntegrationUnavailable):
        svn.commit_files("reviews/SYN-1", {"a.diff": b""}, "m")

    assert svn.commits == []


def test_svn_fake_reads_a_file_as_committed_at_or_before_the_revision():
    """Verify that SVN fake reads a file as committed at or before the revision."""
    svn = FakeSvnAdapter(branches={})
    first = int(svn.commit_files("reviews/SYN-1", {"a.diff": b"one"}, "m"))
    second = int(svn.commit_files("reviews/SYN-1", {"a.diff": b"two"}, "m"))

    assert svn.read_file("reviews/SYN-1/a.diff", first) == b"one"
    assert svn.read_file("reviews/SYN-1/a.diff", second) == b"two"
    assert svn.read_file("reviews/SYN-1/a.diff", second + 5) == b"two"
    assert svn.read_file("reviews/SYN-1/a.diff", first - 1) is None
    assert svn.read_file("reviews/SYN-1/b.diff", second) is None
    assert svn.calls.count("read_file") == 5


def test_svn_fake_outage_on_read_raises_unavailable():
    """Verify that SVN fake outage on read raises unavailable."""
    svn = FakeSvnAdapter(branches={}, fail_on={"read_file"})
    revision = int(svn.commit_files("reviews/SYN-1", {"a.diff": b"x"}, "m"))

    with pytest.raises(IntegrationUnavailable):
        svn.read_file("reviews/SYN-1/a.diff", revision)


def test_svn_fake_repository_link_uses_its_link_base():
    """Verify that SVN fake repository link uses its link base."""
    svn = FakeSvnAdapter(branches={}, link_base="https://svn.example.invalid/repo")

    assert (
        svn.repository_link("reviews/SYN 1")
        == "https://svn.example.invalid/repo/reviews/SYN%201"
    )


@pytest.mark.parametrize(
    ("folder", "name"),
    [
        ("reviews/../trunk", "a.diff"),
        ("reviews/SYN-1@5", "a.diff"),
        ("reviews//SYN-1", "a.diff"),
        ("reviews/SYN-1", "sub/a.diff"),
        ("reviews/SYN-1", "..\\a.diff"),
        ("reviews/SYN-1", "a\n.diff"),
    ],
)
def test_check_commit_paths_refuses_anything_that_leaves_the_folder(
    folder: str, name: str
):
    """Verify that check commit paths refuses anything that leaves the folder."""
    with pytest.raises(ValueError):
        check_commit_paths(folder, [name])


def _build(number: int, name: str, branch: str, description: str = "") -> JenkinsBuild:
    """Build synthetic Jenkins evidence for ticket and branch matching tests."""
    return JenkinsBuild(
        build_number=number,
        name=name,
        description=description,
        branch_parameter=branch,
        result="SUCCESS",
        built_at=datetime(2026, 11, 5, tzinfo=UTC),
    )


def test_jenkins_fake_matches_key_in_name_or_description_and_the_branch_parameter():
    """Verify that Jenkins fake matches key in name or description and the branch
    parameter.
    """
    jenkins = FakeJenkinsAdapter(
        builds=[
            _build(1, "SYN-1 timer fix", "SYN-1-timer-fix"),
            _build(2, "nightly", "SYN-1-timer-fix", description="for SYN-1"),
            _build(3, "SYN-1 timer fix", "trunk"),
            _build(4, "SYN-10 cleanup", "SYN-1-timer-fix"),
            _build(5, "ASYN-1 refactor", "SYN-1-timer-fix"),
            _build(6, "nightly", "SYN-1-timer-fix", description="for ASYN-1"),
        ]
    )

    found = jenkins.find_builds("SYN-1", "SYN-1-timer-fix")

    assert [build.build_number for build in found] == [1, 2]


def test_jenkins_fake_outage_raises_unavailable_naming_jenkins():
    """Verify that Jenkins fake outage raises unavailable naming Jenkins."""
    jenkins = FakeJenkinsAdapter(builds=[], fail_on={"find_builds"})

    with pytest.raises(IntegrationUnavailable) as raised:
        jenkins.find_builds("SYN-1", "SYN-1-timer-fix")

    assert raised.value.source == "Jenkins"


def test_jenkins_adapter_is_read_only():
    """OI-35: the adapter can only find builds, never start one."""
    public = {name for name in vars(JenkinsAdapter) if not name.startswith("_")}

    assert public == {"find_builds"}


def test_svn_fake_lists_a_folders_files_and_nothing_for_a_missing_folder():
    """Closure's listing: the folder's current files; a missing folder is empty."""
    svn = FakeSvnAdapter(branches={}, folders={"reviews/SYN-1": {"notes.txt": b"n"}})
    svn.commit_files("reviews/SYN-1", {"a.diff": b"x"}, "m")

    assert svn.list_files("reviews/SYN-1") == ["a.diff", "notes.txt"]
    assert svn.list_files("reviews/SYN-2") == []


def test_svn_fake_removes_in_the_same_commit_and_reads_none_after_it():
    """A removal is part of the one commit; the file reads as absent from then on."""
    svn = FakeSvnAdapter(branches={})
    first = int(
        svn.commit_files("reviews/SYN-1", {"a.diff": b"x", "b.diff": b"y"}, "m")
    )

    second = int(svn.commit_files("reviews/SYN-1", {"c.diff": b"z"}, "m", ["a.diff"]))

    assert svn.list_files("reviews/SYN-1") == ["b.diff", "c.diff"]
    assert svn.commits[-1].removed == ("a.diff",)
    assert svn.read_file("reviews/SYN-1/a.diff", first) == b"x"
    assert svn.read_file("reviews/SYN-1/a.diff", second) is None


def test_svn_fake_removing_a_file_no_longer_there_fails_and_commits_nothing():
    """svnmucc fails a removal of a missing path, so the whole commit fails (4a)."""
    svn = FakeSvnAdapter(branches={})
    svn.commit_files("reviews/SYN-1", {"a.diff": b"x"}, "m")

    with pytest.raises(IntegrationUnavailable):
        svn.commit_files("reviews/SYN-1", {"b.diff": b"y"}, "m", ["gone.diff"])

    assert len(svn.commits) == 1
    assert svn.list_files("reviews/SYN-1") == ["a.diff"]


def test_svn_fake_refuses_a_removal_that_leaves_the_folder():
    """The adapter's own path guard covers removed names too (SI-svn-write)."""
    svn = FakeSvnAdapter(branches={})

    with pytest.raises(ValueError):
        svn.commit_files("reviews/SYN-1", {"a.diff": b"x"}, "m", ["../b.diff"])
