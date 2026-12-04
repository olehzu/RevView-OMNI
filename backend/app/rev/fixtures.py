"""Synthetic Data for v0.1.0 (``CO-sandbox-development``, section 8.2.10; design/rev.md).

Synthetic Jira Tickets and Review Packages seed the developer-machine slice.
The ticket keys and all fixture values are synthetic; nothing here is production content.
"""

from datetime import UTC, datetime

from app.integration.jenkins import JenkinsBuild
from app.integration.jira import JiraTicket
from app.integration.svn import SvnChangedFile
from app.rev.models import (
    Category,
    ChangedFile,
    Diff,
    Evidence,
    Platform,
    ReviewPackage,
    ReviewPackageStatus,
)

REVIEW_ID = "rev-0001"
JIRA_TICKET_KEY = "SYN-1"
SVN_BRANCH = "SYN-1-timer-fix"


def review_package() -> ReviewPackage:
    return ReviewPackage(
        review_id=REVIEW_ID,
        status=ReviewPackageStatus.IN_PREPARATION,
        jira_ticket_key=JIRA_TICKET_KEY,
    )


def listing_review_packages() -> list[ReviewPackage]:
    """Ten additional synthetic rows for the package index demo."""
    statuses = [
        ReviewPackageStatus.MATERIALS_ASSEMBLED,
        ReviewPackageStatus.PENDING_BUILD_VALIDATION,
        ReviewPackageStatus.IN_PREPARATION,
    ]
    packages: list[ReviewPackage] = []
    for number in range(2, 12):
        status = statuses[(number - 2) % len(statuses)]
        ticket = f"SYN-{number:02d}"
        path = f"code/shared/branches/{ticket}/src/module_{number}.py"
        packages.append(
            ReviewPackage(
                review_id=f"rev-{number:04d}",
                status=status,
                jira_ticket_key=ticket,
                svn_branch=f"{ticket}-change",
                svn_evidence=Evidence.AVAILABLE,
                jenkins_evidence=(
                    Evidence.AVAILABLE
                    if status != ReviewPackageStatus.IN_PREPARATION
                    else None
                ),
                diffs=[
                    Diff(
                        platform=Platform.SHARED,
                        category=Category.CODE,
                        diff=f"Index: {path}\n@@ -1 +1 @@\n-module_{number}\n+module_{number}_updated\n",
                        changed_files=[
                            ChangedFile(
                                path=path,
                                revision=str(1100 + number),
                                repository_link=f"https://svn.example.invalid/repo/{path}",
                                last_author="synthetic.author",
                            )
                        ],
                    )
                ],
            )
        )
    return packages


def changed_file(
    path: str, revision: str | None = "1042", last_author: str | None = "j.rivera"
) -> SvnChangedFile:
    """A Changed File with a synthetic repository link, diff, and last author."""
    link = f"https://svn.example.invalid/repo/{path}"
    return SvnChangedFile(
        path=path,
        revision=revision,
        repository_link=f"{link}?p={revision}" if revision else link,
        last_author=last_author,
        diff=(
            f"Index: {path}\n"
            "===================================================================\n"
            f"--- {path}\t(revision 1041)\n"
            f"+++ {path}\t(working copy)\n"
            "@@ -1 +1 @@\n"
            "-SYNTHETIC_TIMEOUT = 10\n"
            "+SYNTHETIC_TIMEOUT = 20\n"
        ),
    )


def svn_branches() -> dict[str, list[SvnChangedFile]]:
    """The fixture branch touches three Platform x Category pairs; the others are decoys."""
    return {
        SVN_BRANCH: [
            changed_file("tools/shared/branches/SYN-1-timer-fix/src/timer.py"),
            changed_file("code/alpha/branches/SYN-1-timer-fix/src/scheduler.c"),
            changed_file("code/alpha/branches/SYN-1-timer-fix/src/scheduler.h"),
            changed_file("tests/alpha/branches/SYN-1-timer-fix/test_scheduler.c"),
        ],
        "SYN-10-cleanup": [
            changed_file("code/beta/branches/SYN-10-cleanup/src/unused.c"),
        ],
        "OTHER-2-docs": [],
    }


def jenkins_builds() -> list[JenkinsBuild]:
    """Two matching builds, listed oldest first, and two decoys that must not match."""

    def build(
        number: int, name: str, branch: str, result: str, built_at: datetime
    ) -> JenkinsBuild:
        return JenkinsBuild(
            build_number=number,
            name=name,
            description="Synthetic build",
            branch_parameter=branch,
            result=result,
            built_at=built_at,
        )

    return [
        build(
            55,
            "SYN-1 timer fix",
            SVN_BRANCH,
            "FAILURE",
            datetime(2026, 11, 4, 9, 40, 3, tzinfo=UTC),
        ),
        build(
            57,
            "SYN-1 timer fix",
            SVN_BRANCH,
            "SUCCESS",
            datetime(2026, 11, 5, 14, 2, 11, tzinfo=UTC),
        ),
        build(
            58,
            "SYN-1 timer fix",
            "trunk",
            "SUCCESS",
            datetime(2026, 11, 6, 8, 0, 0, tzinfo=UTC),
        ),
        build(
            59,
            "SYN-10 cleanup",
            SVN_BRANCH,
            "SUCCESS",
            datetime(2026, 11, 6, 9, 0, 0, tzinfo=UTC),
        ),
    ]


# The local SVN sandbox demo (sandbox/svn/create_repo.py): one review package per fake
# ticket, and Jenkins Builds for TKT-1001's branch. Jenkins stays a fake.
SANDBOX_TICKETS = {
    "rev-1001": "TKT-1001",  # main path
    "rev-1002": "TKT-1002",  # one Platform only
    "rev-1003": "TKT-1003",  # no branch
    "rev-1004": "TKT-1004",  # two branches
}


def jira_tickets() -> list[JiraTicket]:
    """Synthetic open tickets shown on the Author dashboard."""
    return [
        JiraTicket(
            key="SYN-1",
            title="Reduce timer timeout",
            description="Adjust the shared timer timeout and its scheduler coverage.",
            status="Open",
            linked_requirements=("REQ-101",),
            priority="High",
            assignee="synthetic.author",
            owner="synthetic.author",
            platforms=("shared", "alpha"),
            updated_at="2026-12-03T15:30:00Z",
        ),
        JiraTicket(
            key="SYN-10",
            title="Remove unused cleanup path",
            description="Remove the unused cleanup path from the beta branch.",
            status="In Progress",
            linked_requirements=("REQ-110",),
            priority="Medium",
            assignee=None,
            owner="synthetic.author",
            platforms=("beta",),
            updated_at="2026-12-02T11:05:00Z",
        ),
        JiraTicket(
            key="SYN-12",
            title="Document retry behavior",
            description="Document retry behavior for the review preparation flow.",
            status="Open",
            linked_requirements=(),
            priority="Low",
            assignee="synthetic.reviewer",
            owner="synthetic.author",
            platforms=("shared",),
            updated_at="2026-12-01T09:00:00Z",
        ),
    ]


def sandbox_review_packages() -> list[ReviewPackage]:
    return [
        ReviewPackage(
            review_id=review_id,
            status=ReviewPackageStatus.IN_PREPARATION,
            jira_ticket_key=key,
        )
        for review_id, key in SANDBOX_TICKETS.items()
    ]


def sandbox_jenkins_builds() -> list[JenkinsBuild]:
    return [
        JenkinsBuild(
            build_number=number,
            name=f"Synthetic alpha build TKT-1001 #{number}",
            description="Synthetic build",
            branch_parameter="TKT-1001-timer-fix",
            result=result,
            built_at=built_at,
        )
        for number, result, built_at in [
            (101, "FAILURE", datetime(2026, 11, 18, 15, 10, 0, tzinfo=UTC)),
            (102, "SUCCESS", datetime(2026, 11, 19, 16, 25, 0, tzinfo=UTC)),
        ]
    ]
