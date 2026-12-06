"""Unit tests for UC-REV-assemble-materials: step 3 (classify) and the gaps that leave
nothing to assemble (design/rev.md, Tests)."""

from collections.abc import Sequence

import pytest

from app.integration.jenkins import FakeJenkinsAdapter
from app.integration.svn import FakeSvnAdapter, SvnChangedFile
from app.rev import fixtures
from app.rev.assembly import (
    AssemblyIncomplete,
    AssemblyService,
    UnclassifiablePath,
    classify,
)
from app.rev.models import Category, Evidence, Platform, ReviewPackageStatus
from app.rev.repository import ReviewPackageRepository


@pytest.mark.parametrize("platform", list(Platform))
@pytest.mark.parametrize("category", list(Category))
def test_classify_maps_every_platform_and_category_from_the_path(
    platform: Platform, category: Category
):
    """Verify that classify maps every platform and category from the path."""
    path = f"{category}/{platform}/branches/SYN-1-timer-fix/src/file.c"

    assert classify(path) == (platform, category)


def test_classify_tools_shared_example_from_the_design():
    """Classify the design example as the Shared Platform and Tools Category."""
    path = "tools/shared/branches/SYN-1-timer-fix/src/timer.py"

    assert classify(path) == (Platform.SHARED, Category.TOOLS)


@pytest.mark.parametrize(
    "path",
    [
        "docs/shared/branches/SYN-1-timer-fix/readme.txt",  # unknown category
        "code/apollo/branches/SYN-1-timer-fix/main.c",  # unknown platform
        "code/alpha/trunk/SYN-1-timer-fix/main.c",  # not a branch
        "Code/alpha/branches/SYN-1-timer-fix/main.c",  # case differs from the segment
        "code/alpha/branches/SYN-1-timer-fix",  # no file under the branch
        "code/alpha/branches//main.c",  # no branch name
        "main.c",
    ],
)
def test_classify_refuses_a_path_outside_the_pattern(path: str):
    """Verify that classify refuses a path outside the pattern."""
    with pytest.raises(UnclassifiablePath):
        classify(path)


def _service(
    branches: dict[str, Sequence[SvnChangedFile]],
) -> tuple[AssemblyService, ReviewPackageRepository, FakeJenkinsAdapter]:
    """Build an assembly service with seeded package state and synthetic evidence."""
    repository = ReviewPackageRepository()
    repository.save(fixtures.review_package())
    jenkins = FakeJenkinsAdapter(builds=fixtures.jenkins_builds())
    service = AssemblyService(repository, FakeSvnAdapter(branches=branches), jenkins)
    return service, repository, jenkins


def _assert_refused_with_no_materials_stored(
    service: AssemblyService, repository: ReviewPackageRepository, gap: str
) -> None:
    """Assert assembly failed without retaining stale review materials."""
    with pytest.raises(AssemblyIncomplete) as raised:
        service.assemble(fixtures.REVIEW_ID)

    assert raised.value.status_code == 409
    assert raised.value.code == "ASSEMBLY_INCOMPLETE"
    assert gap in raised.value.message
    # Status unchanged, no materials, and the evidence as observed: SVN answered,
    # Jenkins was not asked.
    assert repository.get(fixtures.REVIEW_ID) == fixtures.review_package().model_copy(
        update={"svn_evidence": Evidence.AVAILABLE}
    )


def test_no_matching_svn_branch_is_assembly_incomplete():
    """Report incomplete assembly when no SVN Branch matches the Jira Ticket."""
    service, repository, jenkins = _service({"OTHER-2-docs": [], "SYN-10-x": []})

    _assert_refused_with_no_materials_stored(service, repository, "No SVN Branch")
    assert jenkins.calls == []


def test_several_matching_svn_branches_is_assembly_incomplete_naming_them():
    """Report incomplete assembly and list the ambiguous matching branches."""
    service, repository, _ = _service({"SYN-1-a": [], "SYN-1-b": []})

    _assert_refused_with_no_materials_stored(service, repository, "SYN-1-a, SYN-1-b")


def test_a_branch_with_no_changed_files_is_assembly_incomplete():
    """Verify that a branch with no changed files is assembly incomplete."""
    service, repository, _ = _service({"SYN-1-timer-fix": []})

    _assert_refused_with_no_materials_stored(service, repository, "no Changed Files")


def test_an_unclassifiable_path_is_assembly_incomplete_naming_the_path():
    """Identify the unclassifiable repository path in the assembly error."""
    path = "docs/shared/branches/SYN-1-timer-fix/readme.txt"
    service, repository, _ = _service(
        {
            "SYN-1-timer-fix": [
                fixtures.changed_file(
                    "code/alpha/branches/SYN-1-timer-fix/src/scheduler.c"
                ),
                fixtures.changed_file(path),
            ]
        }
    )

    _assert_refused_with_no_materials_stored(service, repository, path)


def test_the_fixture_assembles_one_diff_per_platform_and_category_touched():
    """Verify that the fixture assembles one diff per platform and category touched."""
    service, _, _ = _service(fixtures.svn_branches())

    package = service.assemble(fixtures.REVIEW_ID)

    assert package.status == ReviewPackageStatus.MATERIALS_ASSEMBLED
    assert [(d.platform, d.category) for d in package.diffs] == [
        (Platform.SHARED, Category.TOOLS),
        (Platform.ALPHA, Category.CODE),
        (Platform.ALPHA, Category.TESTS),
    ]


def test_each_changed_file_keeps_its_last_author_or_none_when_svn_has_none():
    """Verify that each changed file keeps its last author or None when SVN has None."""
    with_author = "code/alpha/branches/SYN-1-timer-fix/src/scheduler.c"
    without_author = "code/alpha/branches/SYN-1-timer-fix/src/scheduler.h"
    service, _, _ = _service(
        {
            "SYN-1-timer-fix": [
                fixtures.changed_file(with_author, last_author="m.chen"),
                fixtures.changed_file(without_author, last_author=None),
            ]
        }
    )

    package = service.assemble(fixtures.REVIEW_ID)

    authors = {f.path: f.last_author for d in package.diffs for f in d.changed_files}
    assert authors == {with_author: "m.chen", without_author: None}
    # A missing last author is not a gap: the package is still assembled.
    assert package.status == ReviewPackageStatus.MATERIALS_ASSEMBLED
