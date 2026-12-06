"""UC-CLS-close-review (design/cls.md, Tests): the closure store and Export's commit.

Each test gets a fresh store holding the seeded "Notified" package (a real assembly of
the SYN-1 Synthetic Data: one shared file, three alpha files, build #57) and a fresh
SVN fake (section 8.2.10).
"""

import subprocess
import sys
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Any

import docx
import pytest
from docx.document import Document as DocxDocument
from openpyxl import load_workbook

from app.ass.models import (
    AuthorPosition,
    ComplianceAnswer,
    FileAssessment,
    ResolutionStatus,
    ReviewComment,
    SectionAssessment,
    SectionResult,
)
from app.cls.closure_models import (
    ClosureContent,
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


def test_begin_closure_saves_the_record_status_and_event_together() -> None:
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


def test_a_refused_decision_saves_nothing() -> None:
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


def test_begin_closure_of_an_unknown_package_finds_nothing() -> None:
    """No package: no status, nothing saved."""
    begun = ReviewPackageRepository().begin_closure(
        "rev-none", lambda *_: (_record(ReviewPackageStatus.NOTIFIED), _event("x"))
    )

    assert begun.status is None


def test_after_the_freeze_no_finding_is_recorded() -> None:
    """Assessment and finding writes re-check "Notified" under the same lock."""
    repository = _store()
    repository.begin_closure(
        REVIEW_ID,
        lambda *_: (_record(ReviewPackageStatus.NOTIFIED), _event("closure pending")),
    )

    _finding(repository, ResolutionStatus.OPEN)

    assert repository.comments(REVIEW_ID) == []


def test_finish_closure_closes_only_a_pending_review_once() -> None:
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


def test_finish_closure_of_a_notified_review_saves_nothing() -> None:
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


def test_the_nine_diff_names_are_built_from_the_platforms_and_categories() -> None:
    """Exactly ``<ticket>-<platform>-<category>.diff``, never a pattern."""
    names = known_diff_names(TICKET)

    assert len(names) == 9
    assert f"{TICKET}-beta-tests.diff" in names
    assert f"{TICKET}-notes-v2.diff" not in names


def test_commit_removing_stale_diffs_removes_only_those_it_is_not_writing() -> None:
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


def test_plain_commit_lists_and_removes_nothing() -> None:
    """Plain export removes nothing, as in v1.0.0."""
    svn = FakeSvnAdapter(
        branches={}, folders={f"reviews/{TICKET}": {f"{TICKET}-beta-tests.diff": b"x"}}
    )
    service, package = _service(svn)

    service.commit(package, {"a.diff": b"x"}, "Export")

    assert "list_files" not in svn.calls
    assert svn.commits[-1].removed == ()


def test_a_check_before_the_commit_that_raises_stops_it() -> None:
    """Closure's re-check runs inside the lock, before any SVN call."""
    svn = FakeSvnAdapter(branches={})
    service, package = _service(svn)

    def before() -> None:
        """Refuse, as a review no longer "Closure pending" does."""
        raise AppError(409, "REVIEW_NOT_CLOSABLE", "Closed")

    with pytest.raises(AppError):
        service.commit(package, {"a.diff": b"x"}, "m", remove_stale=True, before=before)

    assert svn.calls == []


# --- Close, checklist and record content (design/cls.md, Closure fields) ---

CREATE_TEMPLATES = (
    Path(__file__).resolve().parents[2]
    / "sandbox"
    / "templates"
    / "create_templates.py"
)
SHARED_FILE = "tools/shared/branches/SYN-1-timer-fix/src/timer.py"
ALPHA_FILES = [
    "code/alpha/branches/SYN-1-timer-fix/src/scheduler.c",
    "code/alpha/branches/SYN-1-timer-fix/src/scheduler.h",
    "tests/alpha/branches/SYN-1-timer-fix/test_scheduler.c",
]
# 03:00 UTC is the previous day in Central Time (section 8.2.2).
ASSESSED_AT = datetime(2026, 12, 5, 3, 0, tzinfo=UTC)
CLOSED_AT = datetime(2027, 2, 11, 3, 0, tzinfo=UTC)
CHECKLIST_FILE = f"{TICKET} Review Checklist.xlsx"
RECORD_FILE = f"SYNCO-PRD100-RR-{TICKET}.docx"


@pytest.fixture(scope="module")
def templates(tmp_path_factory: pytest.TempPathFactory) -> ExportSettings:
    """The sandbox script's synthetic templates, written once."""
    out = tmp_path_factory.mktemp("templates")
    subprocess.run(
        [sys.executable, str(CREATE_TEMPLATES), "--out", str(out)],
        check=True,
        capture_output=True,
    )
    return ExportSettings(
        str(out / "synthetic-review-checklist.xlsx"),
        str(out / "synthetic-review-record.docx"),
    )


@pytest.fixture(scope="module")
def items(templates: ExportSettings) -> list[str]:
    """The template's ten Checklist Item names, read independently of the code."""
    assert templates.checklist_template is not None
    sheet = load_workbook(templates.checklist_template)["Review Data - Alpha"]
    return [str(sheet.cell(6, c).value) for c in range(8, 18)]


def _assessment(
    platform: Platform, reviewer: str, files: list[FileAssessment]
) -> SectionAssessment:
    """A saved Section Assessment with a final result."""
    return SectionAssessment(
        review_id=REVIEW_ID,
        platform=platform,
        reviewer_identity=reviewer,
        result=SectionResult.PASS,
        reason=None,
        files=files,
        version=1,
        updated_at_utc=ASSESSED_AT,
    )


def _comment(
    number: int, status: ResolutionStatus, position: str | None
) -> ReviewComment:
    """A stored finding, as UC-ASS-record-findings leaves it."""
    return ReviewComment(
        review_id=REVIEW_ID,
        finding_id=f"F-{number}",
        platform=Platform.ALPHA,
        reviewer_identity="Synthetic Reviewer",
        description=f"Synthetic finding {number}.",
        checklist_item=None,
        file_path=None,
        line=None,
        resolution_status=status,
        author_position=AuthorPosition(position) if position else None,
        author_response_text=None,
        version=1,
        created_at_utc=NOW,
        updated_at_utc=NOW,
    )


def _content(
    assessments: list[SectionAssessment],
    findings: list[ReviewComment],
    disposition: str | None = "F-2 accepted for the next release.",
) -> ClosureContent:
    """What closure hands Export's generate."""
    record = _record(ReviewPackageStatus.CLOSURE_PENDING).model_copy(
        update={
            "final_status": FinalStatus.CLOSED_WITH_FINDINGS,
            "disposition": disposition,
        }
    )
    return ClosureContent(record, CLOSED_AT, assessments, findings)


def _generate(
    templates: ExportSettings, closure: ClosureContent | None
) -> dict[str, bytes]:
    """Export's generate over the seeded package and fresh templates."""
    repository = _store()
    package = repository.get(REVIEW_ID)
    assert package is not None
    service = ExportService(
        repository,
        TemplateStore(templates),
        FakeSvnAdapter(branches={}),
        "SYNCO-PRD100",
    )
    return service.generate(package, closure)


def _rows(content: bytes, platform: str) -> list[list[Any]]:
    """A tab's values from row 7, columns A to W."""
    sheet = load_workbook(BytesIO(content))[f"Review Data - {platform}"]
    return [list(r) for r in sheet.iter_rows(min_row=7, max_col=23, values_only=True)]


def _answered(items: list[str], answer: str = "Y") -> dict[str, ComplianceAnswer]:
    """Every item answered alike."""
    return {item: ComplianceAnswer(answer) for item in items}


def test_close_checklist_holds_each_files_reviewer_date_answers_and_comment(
    templates: ExportSettings, items: list[str]
) -> None:
    """Close, checklist content: matched by the row's path, under each item's column."""
    alpha_answers = _answered(items) | {items[3]: ComplianceAnswer.N}
    alpha = _assessment(
        Platform.ALPHA,
        "Synthetic Reviewer",
        [
            FileAssessment(
                path=path,
                answers=alpha_answers
                | ({items[9]: ComplianceAnswer.NOT_APPLICABLE} if n == 2 else {}),
                comment="Check the bound." if n == 0 else None,
            )
            for n, path in enumerate(ALPHA_FILES)
        ],
    )
    shared = _assessment(
        Platform.SHARED,
        "Synthetic Reviewer 2",
        [
            FileAssessment(
                path=SHARED_FILE,
                # An answer to an item no longer in the template is not written.
                answers=_answered(items) | {"Retired item": ComplianceAnswer.N},
            )
        ],
    )

    files = _generate(templates, _content([alpha, shared], []))

    rows = _rows(files[CHECKLIST_FILE], "Alpha")
    assert [r[0] for r in rows[:3]] == [p.rsplit("/", 1)[-1] for p in ALPHA_FILES]
    for n, row in enumerate(rows[:3]):
        assert row[5] == "Synthetic Reviewer"  # F, Reviewer
        assert row[6] == "2026-12-04"  # G, Review Date in Central Time
        expected = ["Y"] * 10
        expected[3] = "N"
        if n == 2:
            expected[9] = "N/A"
        assert row[7:17] == expected  # H to Q, one per Checklist Item
        assert row[17] == ("Check the bound." if n == 0 else None)  # R
        assert row[18:23] == [None] * 5  # Author Response onward stays blank
    assert all(row[0] is None for row in rows[3:])
    shared_rows = _rows(files[CHECKLIST_FILE], "Shared")
    assert shared_rows[0][5:17] == ["Synthetic Reviewer 2", "2026-12-04", *["Y"] * 10]
    assert all(
        cell is None for row in _rows(files[CHECKLIST_FILE], "Beta") for cell in row
    )


def test_close_checklist_writes_by_item_name_not_by_position(
    templates: ExportSettings, items: list[str], tmp_path: Path
) -> None:
    """Two item columns swapped in the template: each answer follows its item."""
    assert templates.checklist_template is not None
    workbook = load_workbook(templates.checklist_template)
    for title in workbook.sheetnames:
        if title.startswith("Review Data - "):
            sheet = workbook[title]
            first, second = sheet.cell(6, 8).value, sheet.cell(6, 9).value
            sheet.cell(6, 8).value, sheet.cell(6, 9).value = second, first
    swapped = tmp_path / "swapped.xlsx"
    workbook.save(swapped)
    alpha = _assessment(
        Platform.ALPHA,
        "Synthetic Reviewer",
        [
            FileAssessment(
                path=p, answers=_answered(items) | {items[0]: ComplianceAnswer.N}
            )
            for p in ALPHA_FILES
        ],
    )
    shared = _assessment(
        Platform.SHARED,
        "Synthetic Reviewer",
        [FileAssessment(path=SHARED_FILE, answers=_answered(items))],
    )
    settings = ExportSettings(str(swapped), templates.record_template)

    files = _generate(settings, _content([alpha, shared], []))

    row = _rows(files[CHECKLIST_FILE], "Alpha")[0]
    assert row[7:9] == ["Y", "N"]  # items[0] now sits in column I


def test_without_a_closure_the_checklist_is_exports(
    templates: ExportSettings,
) -> None:
    """Close, checklist content: no closure, no Reviewer columns filled."""
    files = _generate(templates, None)

    rows = _rows(files[CHECKLIST_FILE], "Alpha")
    assert all(cell is None for row in rows for cell in row[5:])


def _document(content: bytes) -> DocxDocument:
    """Open a generated Review Record."""
    return docx.Document(BytesIO(content))


def _value(document: DocxDocument, label: str) -> str:
    """The value cell right of the one row labelled ``label``."""
    rows = [
        row
        for table in document.tables
        for row in table.rows
        if row.cells[0].text.strip() == label
    ]
    assert len(rows) == 1, label
    return str(rows[0].cells[1].text)


def _findings_rows(document: DocxDocument) -> list[list[str]]:
    """The findings table's rows below its header, as cell text."""
    table = next(
        t
        for t in document.tables
        if [c.text for c in t.rows[0].cells][:2] == ["#", "Finding"]
    )
    return [[c.text for c in row.cells] for row in table.rows[1:]]


def _reviewers(*names: str) -> list[SectionAssessment]:
    """One assessment per name, on alternating sections."""
    platforms = [Platform.ALPHA, Platform.SHARED, Platform.BETA]
    return [_assessment(platforms[n % 3], name, []) for n, name in enumerate(names)]


def test_close_record_holds_date_reviewers_outcome_and_findings(
    templates: ExportSettings,
) -> None:
    """Close, record content: every closure field, the template's own text kept."""
    assert templates.record_template is not None
    template = docx.Document(templates.record_template)
    decision = _findings_rows(template)[0][2]
    findings = [
        _comment(1, ResolutionStatus.CONCURRED, "concur"),
        _comment(2, ResolutionStatus.DISPUTED, "dispute"),
        _comment(3, ResolutionStatus.OPEN, None),
    ]

    files = _generate(
        templates, _content(_reviewers("Zed Reviewer", "Ann Reviewer"), findings)
    )

    document = _document(files[RECORD_FILE])
    assert _value(document, "Date closed") == "2027-02-10"  # Central date
    assert _value(document, "Reviewer 1") == "Ann Reviewer"
    assert _value(document, "Reviewer 2") == "Zed Reviewer"
    texts = [p.text for p in document.paragraphs]
    notes = texts.index("Notes")
    assert texts[notes + 1] == (
        "Final review outcome: closed-with-findings. "
        f"Closed by {CLOSER} on 2027-02-10.\n"
        "Disposition: F-2 accepted for the next release."
    )
    template_texts = [p.text for p in template.paragraphs]
    assert texts[notes + 2] == template_texts[template_texts.index("Notes") + 1]
    rows = _findings_rows(document)
    assert [r[0] for r in rows[:3]] == ["F-1", "F-2", "F-3"]
    assert rows[0][1] == "Synthetic finding 1.\nStatus: concurred. Author: concur."
    assert rows[1][1] == "Synthetic finding 2.\nStatus: disputed. Author: dispute."
    assert rows[2][1] == "Synthetic finding 3.\nStatus: open. Author: no response."
    assert all(r[2] == decision for r in rows)  # Decision checkboxes unchanged
    assert rows[3][0] == "4."  # template rows left over stay as they are


def test_a_third_reviewer_joins_the_last_reviewer_row(
    templates: ExportSettings,
) -> None:
    """More Reviewers than rows: the last row lists the rest after ``, ``."""
    files = _generate(templates, _content(_reviewers("C", "A", "B"), []))

    document = _document(files[RECORD_FILE])
    assert _value(document, "Reviewer 1") == "A"
    assert _value(document, "Reviewer 2") == "B, C"


def test_no_disposition_leaves_only_the_outcome_line(templates: ExportSettings) -> None:
    """The disposition line appears only when there is one."""
    files = _generate(templates, _content(_reviewers("A"), [], disposition=None))

    texts = [p.text for p in _document(files[RECORD_FILE]).paragraphs]
    assert texts[texts.index("Notes") + 1].endswith(
        f"Closed by {CLOSER} on 2027-02-10."
    )


def test_more_findings_than_template_rows_adds_rows(templates: ExportSettings) -> None:
    """Rows are added by copying the last row; every finding is listed."""
    findings = [_comment(n, ResolutionStatus.OPEN, None) for n in range(1, 8)]

    files = _generate(templates, _content(_reviewers("A"), findings))

    rows = _findings_rows(_document(files[RECORD_FILE]))
    assert [r[0] for r in rows] == [f"F-{n}" for n in range(1, 8)]
    assert rows[6][2] == rows[0][2]  # the copied row keeps the Decision content


def test_without_a_closure_the_record_is_exports(templates: ExportSettings) -> None:
    """No closure: Date closed, Reviewers, Notes, and findings as the template has them."""
    assert templates.record_template is not None
    template = docx.Document(templates.record_template)

    document = _document(_generate(templates, None)[RECORD_FILE])

    assert _value(document, "Date closed") == _value(template, "Date closed")
    assert _value(document, "Reviewer 1") == _value(template, "Reviewer 1")
    assert _findings_rows(document) == _findings_rows(template)
    texts = [p.text for p in document.paragraphs]
    template_texts = [p.text for p in template.paragraphs]
    assert (
        texts[texts.index("Notes") + 1]
        == template_texts[template_texts.index("Notes") + 1]
    )
