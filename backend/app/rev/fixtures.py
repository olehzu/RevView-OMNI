"""Synthetic Data for the local demo (``CO-sandbox-development``, section 8.2.10).

The seeded review package, seven fake Jira tickets, and SVN/Jenkins history contain no
production content.
"""

from datetime import UTC, datetime

from app.integration.jenkins import FakeJenkinsAdapter, JenkinsBuild
from app.integration.jira import JiraTicket
from app.integration.svn import FakeSvnAdapter, SvnChangedFile
from app.rev.assembly import AssemblyService
from app.rev.creation import SYNTHETIC_AUTHOR
from app.rev.models import ReviewPackage, ReviewPackageStatus
from app.rev.repository import ReviewPackageRepository

REVIEW_ID = "rev-0001"
NOTIFIED_REVIEW_ID = "rev-0002"
JIRA_TICKET_KEY = "SYN-1"
SVN_BRANCH = "SYN-1-timer-fix"


def jira_tickets() -> list[JiraTicket]:
    """Synthetic dashboard and ticket-detail records for the local demo."""
    return [
        JiraTicket(
            key="TKT-1001",
            title="Prevent scheduler rollover after a missed timer tick",
            status="In Progress",
            owner="Synthetic Owner A",
            assignee="Synthetic Assignee A",
            priority="High",
            platforms=("shared", "alpha"),
            updated_at=datetime(2026, 12, 1, 16, 20, tzinfo=UTC),
            description=(
                "When a periodic task misses one timer interrupt, the scheduler may "
                "apply the elapsed interval twice and shift later deadlines. Advance "
                "the next deadline once and cover the missed-tick case with a "
                "regression test."
            ),
        ),
        JiraTicket(
            key="TKT-1002",
            title="Ignore duplicate telemetry samples after reconnect",
            status="Open",
            owner="Synthetic Owner B",
            assignee="Synthetic Assignee B",
            priority="Medium",
            platforms=("alpha",),
            updated_at=datetime(2026, 11, 30, 14, 5, tzinfo=UTC),
            description=(
                "A reconnect can replay the most recent telemetry sample. Detect a "
                "replayed sample using its sequence value so it is not counted twice."
            ),
        ),
        JiraTicket(
            key="TKT-1003",
            title="Preserve fault code during concurrent sensor reset",
            status="Ready for Review",
            owner="Synthetic Owner C",
            assignee="Synthetic Assignee C",
            priority="High",
            platforms=("beta",),
            updated_at=datetime(2026, 11, 29, 18, 45, tzinfo=UTC),
            description=(
                "A sensor reset racing with fault reporting can clear the code "
                "before it is recorded. Preserve the active fault code until the "
                "reporting operation completes."
            ),
        ),
        JiraTicket(
            key="TKT-1004",
            title="Validate configuration before loading the control profile",
            status="In Progress",
            owner="Synthetic Owner D",
            assignee="Synthetic Assignee D",
            priority="Medium",
            platforms=("shared", "beta"),
            updated_at=datetime(2026, 11, 28, 12, 0, tzinfo=UTC),
            description=(
                "Reject an invalid control configuration before the profile is "
                "loaded, and report which configuration field needs correction."
            ),
        ),
        JiraTicket(
            key="TKT-1005",
            title="Prevent stale calibration values after unit conversion",
            status="Open",
            owner="Synthetic Owner A",
            assignee="Synthetic Assignee E",
            priority="Low",
            platforms=("alpha", "beta"),
            updated_at=datetime(2026, 11, 27, 9, 15, tzinfo=UTC),
            description=(
                "Changing the selected unit can leave the previous calibration "
                "value in the next calculation. Recompute the converted value from "
                "the current calibration source."
            ),
        ),
        JiraTicket(
            key="TKT-1006",
            title="Handle an empty diagnostic response without retrying forever",
            status="Blocked",
            owner="Synthetic Owner E",
            assignee="Synthetic Assignee F",
            priority="Medium",
            platforms=("shared",),
            updated_at=datetime(2026, 11, 26, 11, 30, tzinfo=UTC),
            description=(
                "An empty diagnostic response currently causes an unbounded retry. "
                "Stop after the supported retry policy and surface the incomplete "
                "response for follow-up."
            ),
        ),
        JiraTicket(
            key="TKT-1007",
            title="Keep event ordering stable when timestamps are equal",
            status="Ready for Review",
            owner="Synthetic Owner B",
            assignee="Synthetic Assignee G",
            priority="Low",
            platforms=("alpha", "beta"),
            updated_at=datetime(2026, 11, 25, 16, 10, tzinfo=UTC),
            description=(
                "Events with identical timestamps can change order between runs. "
                "Use a stable secondary key so equal-time events render consistently."
            ),
        ),
    ]


def review_package() -> ReviewPackage:
    """Build the original Synthetic Data Review Package available at startup."""
    return ReviewPackage(
        review_id=REVIEW_ID,
        status=ReviewPackageStatus.IN_PREPARATION,
        jira_ticket_key=JIRA_TICKET_KEY,
    )


def notified_review_package() -> ReviewPackage:
    """A package already "Notified", so a Reviewer can reach assessment until
    UC-NOT-notify-reviewers is built (design/ass.md, Key decisions).

    Its materials come from a real assembly of the SYN-1 Synthetic Data: Diffs on the
    shared and alpha Platforms, a Review Checklist with those two tabs, and build #57
    preselected, so its tabs equal its Diffs by construction (``BR-diff-checklist-match``).
    """
    repository = ReviewPackageRepository()
    repository.save(
        ReviewPackage(
            review_id=NOTIFIED_REVIEW_ID,
            status=ReviewPackageStatus.IN_PREPARATION,
            jira_ticket_key=JIRA_TICKET_KEY,
            author_identity=SYNTHETIC_AUTHOR,
        )
    )
    assembled = AssemblyService(
        repository,
        FakeSvnAdapter(branches=svn_branches()),
        FakeJenkinsAdapter(builds=jenkins_builds()),
    ).assemble(NOTIFIED_REVIEW_ID)
    return assembled.model_copy(update={"status": ReviewPackageStatus.NOTIFIED})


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
    """Synthetic history for the seeded package and the TKT-1001 demo review."""
    return {
        SVN_BRANCH: [
            changed_file("tools/shared/branches/SYN-1-timer-fix/src/timer.py"),
            changed_file("code/alpha/branches/SYN-1-timer-fix/src/scheduler.c"),
            changed_file("code/alpha/branches/SYN-1-timer-fix/src/scheduler.h"),
            changed_file("tests/alpha/branches/SYN-1-timer-fix/test_scheduler.c"),
        ],
        "TKT-1001-timer-fix": [
            changed_file(
                "tools/shared/branches/TKT-1001-timer-fix/src/scheduler_timer.py"
            ),
            changed_file("code/alpha/branches/TKT-1001-timer-fix/src/scheduler.c"),
            changed_file(
                "tests/alpha/branches/TKT-1001-timer-fix/test_scheduler_timer.c"
            ),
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
        """Create a fixture build with its synthetic date, result, and branch."""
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
        build(
            1001,
            "TKT-1001 scheduler timer fix",
            "TKT-1001-timer-fix",
            "SUCCESS",
            datetime(2026, 12, 1, 17, 0, 0, tzinfo=UTC),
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


def sandbox_review_packages() -> list[ReviewPackage]:
    """Build Review Packages for the local SVN sandbox scenarios."""
    return [
        ReviewPackage(
            review_id=review_id,
            status=ReviewPackageStatus.IN_PREPARATION,
            jira_ticket_key=key,
        )
        for review_id, key in SANDBOX_TICKETS.items()
    ]


def sandbox_jenkins_builds() -> list[JenkinsBuild]:
    """Build the synthetic Jenkins evidence for matching SVN sandbox branches."""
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
