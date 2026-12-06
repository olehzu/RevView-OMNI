"""UC-CLS-close-review (design/cls.md, Tests): the closure store and Export's commit.

Each test gets a fresh store holding the seeded "Notified" package (a real assembly of
the SYN-1 Synthetic Data: one shared file, three alpha files, build #57) and a fresh
SVN fake (section 8.2.10).
"""

from datetime import UTC, datetime

import pytest

from app.ass.models import ResolutionStatus, ReviewComment, SectionAssessment
from app.cls.closure_models import (
    ClosureRecord,
    FinalStatus,
    FindingSummary,
)
from app.cls.export import ExportService, known_diff_names
from app.cls.settings import ExportSettings
from app.cls.templates import TemplateStore
from app.errors import AppError
from app.integration.svn import FakeSvnAdapter
from app.rev import fixtures
from app.rev.models import AuditEvent, Platform, ReviewPackage, ReviewPackageStatus
from app.rev.repository import ReviewPackageRepository

REVIEW_ID = fixtures.NOTIFIED_REVIEW_ID
TICKET = fixtures.JIRA_TICKET_KEY  # "SYN-1"
NOW = datetime(2027, 2, 10, 16, 2, 11, tzinfo=UTC)
CLOSER = "Synthetic Author"


def _store() -> ReviewPackageRepository:
    """A store holding only the seeded "Notified" package."""
    repository = ReviewPackageRepository()
    repository.save(fixtures.notified_review_package())
    return repository


def _record(status: ReviewPackageStatus) -> ClosureRecord:
    """A captured outcome with no findings."""
    return ClosureRecord(
        review_id=REVIEW_ID,
        status=status,
        final_status=FinalStatus.PASS,
        disposition=None,
        findings_summary=FindingSummary(counts={}, findings=[]),
        closed_by=CLOSER,
        requested_at_utc=NOW,
    )


def _event(action: str) -> AuditEvent:
    """An Audit Event for the review, as closure records it."""
    return AuditEvent(
        event_id=f"evt-{action}",
        actor_identity=CLOSER,
        action=action,
        review_id=REVIEW_ID,
        result="pass",
        occurred_at_utc=NOW,
    )


def _finding(repository: ReviewPackageRepository, status: ResolutionStatus) -> None:
    """Record one finding through the store, as UC-ASS-record-findings does."""
    draft = ReviewComment(
        review_id=REVIEW_ID,
        finding_id="F-0",
        platform=Platform.ALPHA,
        reviewer_identity="Synthetic Reviewer",
        description="Synthetic finding.",
        checklist_item=None,
        file_path=None,
        line=None,
        resolution_status=status,
        author_position=None,
        author_response_text=None,
        version=1,
        created_at_utc=NOW,
        updated_at_utc=NOW,
    )
    repository.create_comment(
        draft, lambda _: _event("finding recorded"), ReviewPackageStatus.NOTIFIED
    )


def _status(repository: ReviewPackageRepository) -> ReviewPackageStatus:
    """The stored package's status."""
    package = repository.get(REVIEW_ID)
    assert package is not None
    return package.status


# --- The store's two transitions (design/cls.md, Implementation rules) ---


def test_begin_closure_saves_the_record_status_and_event_together():
    """Steps 2-3: the decision sees the stored findings; all three are saved."""
    repository = _store()
    _finding(repository, ResolutionStatus.OPEN)
    events_before = len(repository.audit_events())
    seen: list[list[str]] = []

    def decide(
        package: ReviewPackage,
        assessments: list[SectionAssessment],
        comments: list[ReviewComment],
    ) -> tuple[ClosureRecord, AuditEvent]:
        """Accept, recording which findings the decision saw."""
        seen.append([c.finding_id for c in comments])
        return _record(ReviewPackageStatus.NOTIFIED), _event("closure pending")

    begun = repository.begin_closure(REVIEW_ID, decide)

    assert begun.status == ReviewPackageStatus.CLOSURE_PENDING
    assert begun.record is not None
    assert begun.record.status == ReviewPackageStatus.CLOSURE_PENDING
    assert seen == [["F-1"]]
    assert _status(repository) == ReviewPackageStatus.CLOSURE_PENDING
    assert repository.closure(REVIEW_ID) == begun.record
    events = repository.audit_events()
    assert len(events) == events_before + 1
    assert events[-1].action == "closure pending"


def test_a_refused_decision_saves_nothing():
    """A check that raises leaves the review "Notified", with no record or event."""
    repository = _store()

    def decide(*_: object) -> tuple[ClosureRecord, AuditEvent]:
        """Refuse, as a failed closure check does."""
        raise AppError(409, "CLOSURE_SECTIONS_INCOMPLETE", "alpha: unassessed")

    with pytest.raises(AppError):
        repository.begin_closure(REVIEW_ID, decide)

    assert _status(repository) == ReviewPackageStatus.NOTIFIED
    assert repository.closure(REVIEW_ID) is None
    assert repository.audit_events() == []


@pytest.mark.parametrize(
    "status",
    [ReviewPackageStatus.MATERIALS_ASSEMBLED, ReviewPackageStatus.CLOSURE_PENDING],
)
def test_begin_closure_checks_only_a_notified_package(status: ReviewPackageStatus):
    """Any other status is reported back and nothing is decided or saved."""
    repository = _store()
    package = repository.get(REVIEW_ID)
    assert package is not None
    repository.save(package.model_copy(update={"status": status}))

    def decide(*_: object) -> tuple[ClosureRecord, AuditEvent]:
        """Fail the test if called."""
        raise AssertionError("decided on a package that is not Notified")

    begun = repository.begin_closure(REVIEW_ID, decide)

    assert begun.status == status
    assert begun.record is None
    assert repository.closure(REVIEW_ID) is None


def test_begin_closure_of_an_unknown_package_finds_nothing():
    """No package: no status, nothing saved."""
    begun = ReviewPackageRepository().begin_closure(
        "rev-none", lambda *_: (_record(ReviewPackageStatus.NOTIFIED), _event("x"))
    )

    assert begun.status is None


def test_after_the_freeze_no_finding_is_recorded():
    """Assessment and finding writes re-check "Notified" under the same lock."""
    repository = _store()
    repository.begin_closure(
        REVIEW_ID,
        lambda *_: (_record(ReviewPackageStatus.NOTIFIED), _event("closure pending")),
    )

    _finding(repository, ResolutionStatus.OPEN)

    assert repository.comments(REVIEW_ID) == []


def test_finish_closure_closes_only_a_pending_review_once():
    """Step 5 saves the commit's details, "Closed", and the event; a second does not."""
    repository = _store()
    begun = repository.begin_closure(
        REVIEW_ID,
        lambda *_: (_record(ReviewPackageStatus.NOTIFIED), _event("closure pending")),
    )
    assert begun.record is not None
    closed = begun.record.model_copy(
        update={"closed_at_utc": NOW, "folder": f"reviews/{TICKET}", "revision": "7"}
    )

    assert repository.finish_closure(closed, _event("review closed")) is True
    assert repository.finish_closure(closed, _event("review closed")) is False

    assert _status(repository) == ReviewPackageStatus.CLOSED
    record = repository.closure(REVIEW_ID)
    assert record is not None
    assert record.status == ReviewPackageStatus.CLOSED
    assert record.revision == "7"
    actions = [e.action for e in repository.audit_events()]
    assert actions == ["closure pending", "review closed"]


def test_finish_closure_of_a_notified_review_saves_nothing():
    """A review never frozen cannot be marked "Closed"."""
    repository = _store()

    closed = repository.finish_closure(
        _record(ReviewPackageStatus.CLOSED), _event("review closed")
    )

    assert closed is False
    assert _status(repository) == ReviewPackageStatus.NOTIFIED
    assert repository.audit_events() == []


# --- Export's commit, as closure calls it (design/cls.md, Files and names) ---


def _service(svn: FakeSvnAdapter) -> tuple[ExportService, ReviewPackage]:
    """Export's service over the seeded package, with no templates needed."""
    repository = _store()
    package = repository.get(REVIEW_ID)
    assert package is not None
    service = ExportService(
        repository, TemplateStore(ExportSettings()), svn, "SYNCO-PRD100"
    )
    return service, package


def test_the_nine_diff_names_are_built_from_the_platforms_and_categories():
    """Exactly ``<ticket>-<platform>-<category>.diff``, never a pattern."""
    names = known_diff_names(TICKET)

    assert len(names) == 9
    assert f"{TICKET}-beta-tests.diff" in names
    assert f"{TICKET}-notes-v2.diff" not in names


def test_commit_removing_stale_diffs_removes_only_those_it_is_not_writing():
    """A stale Diff goes; a hand-added file and a Diff being written stay."""
    folder = f"reviews/{TICKET}"
    svn = FakeSvnAdapter(
        branches={},
        folders={
            folder: {
                f"{TICKET}-beta-tests.diff": b"old",
                f"{TICKET}-alpha-code.diff": b"old",
                f"{TICKET}-notes-v2.diff": b"n",
                "notes.txt": b"t",
            }
        },
    )
    service, package = _service(svn)

    result = service.commit(
        package,
        {f"{TICKET}-alpha-code.diff": b"new"},
        "Close review",
        remove_stale=True,
    )

    assert svn.commits[-1].removed == (f"{TICKET}-beta-tests.diff",)
    assert svn.list_files(folder) == [
        f"{TICKET}-alpha-code.diff",
        f"{TICKET}-notes-v2.diff",
        "notes.txt",
    ]
    assert result.folder == folder
    assert result.revision == svn.commits[-1].revision


def test_plain_commit_lists_and_removes_nothing():
    """Plain export removes nothing, as in v1.0.0."""
    svn = FakeSvnAdapter(
        branches={}, folders={f"reviews/{TICKET}": {f"{TICKET}-beta-tests.diff": b"x"}}
    )
    service, package = _service(svn)

    service.commit(package, {"a.diff": b"x"}, "Export")

    assert "list_files" not in svn.calls
    assert svn.commits[-1].removed == ()


def test_a_check_before_the_commit_that_raises_stops_it():
    """Closure's re-check runs inside the lock, before any SVN call."""
    svn = FakeSvnAdapter(branches={})
    service, package = _service(svn)

    def before() -> None:
        """Refuse, as a review no longer "Closure pending" does."""
        raise AppError(409, "REVIEW_NOT_CLOSABLE", "Closed")

    with pytest.raises(AppError):
        service.commit(package, {"a.diff": b"x"}, "m", remove_stale=True, before=before)

    assert svn.calls == []
