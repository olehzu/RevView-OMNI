"""UC-CLS-close-review (design/cls.md, Tests): the closure store and Export's commit.

Each test gets a fresh store holding the seeded "Notified" package (a real assembly of
the SYN-1 Synthetic Data: one shared file, three alpha files, build #57) and a fresh
SVN fake (section 8.2.10).
"""

import logging
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Any

import docx
import pytest
from docx.document import Document as DocxDocument
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.ass.criteria import ChecklistCriteria
from app.ass.identity import caller_identity
from app.ass.models import (
    AuthorPosition,
    ComplianceAnswer,
    FileAssessment,
    ResolutionStatus,
    ReviewComment,
    SectionAssessment,
    SectionResult,
)
from app.ass.router import get_clock
from app.cls import export as export_module
from app.cls.closure import (
    CLOSURE_PENDING,
    REVIEW_CLOSED,
    CloseRequest,
    ClosureService,
)
from app.cls.closure_models import (
    ClosureContent,
    ClosureRecord,
    FinalStatus,
    FindingSummary,
)
from app.cls.export import ExportService, known_diff_names
from app.cls.router import closer_identity, get_closure_clock, get_export_settings
from app.cls.settings import ExportSettings
from app.cls.templates import TemplateStore
from app.errors import AppError
from app.integration.svn import FakeSvnAdapter
from app.main import app
from app.rev import fixtures
from app.rev.models import (
    AuditEvent,
    MissingMaterial,
    Platform,
    ReviewPackage,
    ReviewPackageStatus,
)
from app.rev.repository import ReviewPackageRepository
from app.rev.router import get_repository, get_svn_adapter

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


# --- Through the API (design/cls.md, Tests: Close …) ---

BASE = f"/api/v1/review-packages/{REVIEW_ID}"
CLOSE = f"{BASE}/closure"
REQUESTED_AT = datetime(2027, 2, 10, 16, 2, 11, tzinfo=UTC)
ATTEMPT_AT = datetime(2027, 2, 10, 16, 2, 13, tzinfo=UTC)
REVIEWER = "Synthetic Reviewer"


class Clock:
    """A settable clock (section 8.2.2): each read returns the next queued time."""

    def __init__(self, *times: datetime) -> None:
        """Queue the times; the last one repeats."""
        self.times = list(times)

    def __call__(self) -> datetime:
        """Return the next queued time."""
        return self.times.pop(0) if len(self.times) > 1 else self.times[0]


@dataclass
class World:
    """The API over a fresh store, SVN fake, templates, clock, and caller."""

    client: TestClient
    repository: ReviewPackageRepository
    svn: FakeSvnAdapter
    settings: ExportSettings
    items: list[str]
    clock: Clock
    reviewer: list[str]
    closer: list[str]

    def assess(
        self,
        platform: str,
        result: str | None = "pass",
        reason: str | None = None,
        reviewer: str = REVIEWER,
    ) -> None:
        """Save a complete grid with ``result`` as ``reviewer`` (UC-ASS-assess)."""
        self.reviewer[0] = reviewer
        paths = ALPHA_FILES if platform == "alpha" else [SHARED_FILE]
        section = self.client.get(f"{BASE}/review-sections/{platform}").json()["data"]
        version = next(
            (
                a["version"]
                for a in section["assessments"]
                if a["reviewer_identity"] == reviewer
            ),
            0,
        )
        response = self.client.put(
            f"{BASE}/review-sections/{platform}/assessment",
            json={
                "files": [
                    {"path": p, "answers": {i: "Y" for i in self.items}} for p in paths
                ],
                "result": result,
                "reason": reason,
                "version": version,
            },
        )
        assert response.status_code == 200, response.json()
        self.reviewer[0] = REVIEWER

    def assess_all(self) -> None:
        """Both sections pass, one Reviewer each."""
        self.assess("shared")
        self.assess("alpha")

    def finding(self, position: str | None = None) -> str:
        """Record a finding on alpha; the Author concurs or disputes if given."""
        response = self.client.post(
            f"{BASE}/findings", json={"platform": "alpha", "description": "Synthetic."}
        )
        assert response.status_code == 201, response.json()
        finding_id = str(response.json()["data"]["finding_id"])
        if position is not None:
            answered = self.client.put(
                f"{BASE}/findings/{finding_id}/author-response",
                json={"position": position, "text": "Synthetic reply.", "version": 1},
            )
            assert answered.status_code == 200, answered.json()
        return finding_id

    def seen(self) -> dict[str, Any]:
        """What the closer's page shows, read as the Closure panel reads it."""
        sections = self.client.get(f"{BASE}/review-sections").json()["data"]
        findings = self.client.get(f"{BASE}/findings").json()["data"]
        return {
            "findings": [
                {"finding_id": f["finding_id"], "version": f["version"]}
                for f in findings["findings"]
            ],
            "sections": [
                {
                    "platform": s["platform"],
                    "reviewer_identity": a["reviewer_identity"],
                    "state": a["state"],
                }
                for s in sections["sections"]
                for a in s["assessments"]
            ],
        }

    def close(self, seen: dict[str, Any] | None = None, **body: Any) -> Any:
        """Close from "Notified" with the page's current ``seen``."""
        body["seen"] = self.seen() if seen is None else seen
        return self.client.post(CLOSE, json=body)

    def retry(self, **body: Any) -> Any:
        """Retry from "Closure pending", with no body unless one is given."""
        return self.client.post(CLOSE, json=body) if body else self.client.post(CLOSE)

    def status(self) -> str:
        """The stored package's status."""
        return str(_status(self.repository))

    def events(self, *actions: str) -> list[AuditEvent]:
        """The review's Audit Events with these actions."""
        return [e for e in self.repository.audit_events() if e.action in actions]


@pytest.fixture
def world(
    templates: ExportSettings, items: list[str], tmp_path: Path
) -> Iterator[World]:
    """Wire a fresh store, SVN fake, template copies, clock, and callers in."""
    assert templates.checklist_template and templates.record_template
    checklist = shutil.copy(templates.checklist_template, tmp_path)
    record = shutil.copy(templates.record_template, tmp_path)
    repository = _store()
    svn = FakeSvnAdapter(branches={}, link_base="https://svn.example.invalid/repo")
    w = World(
        TestClient(app, raise_server_exceptions=False),
        repository,
        svn,
        ExportSettings(str(checklist), str(record)),
        items,
        Clock(REQUESTED_AT, ATTEMPT_AT),
        [REVIEWER],
        [CLOSER],
    )
    app.dependency_overrides[get_repository] = lambda: repository
    app.dependency_overrides[get_svn_adapter] = lambda: w.svn
    app.dependency_overrides[get_export_settings] = lambda: w.settings
    app.dependency_overrides[get_clock] = lambda: lambda: NOW
    app.dependency_overrides[get_closure_clock] = lambda: w.clock
    app.dependency_overrides[caller_identity] = lambda: w.reviewer[0]
    app.dependency_overrides[closer_identity] = lambda: w.closer[0]
    yield w
    for dependency in (
        get_repository,
        get_svn_adapter,
        get_export_settings,
        get_clock,
        get_closure_clock,
        caller_identity,
        closer_identity,
    ):
        app.dependency_overrides.pop(dependency, None)


def _error(response: Any, status: int, code: str) -> str:
    """Assert the envelope's error and return its message."""
    assert response.status_code == status, response.json()
    error = response.json()["error"]
    assert error["code"] == code
    return str(error["message"])


def _unchanged(w: World) -> None:
    """Refused before the freeze: "Notified", no record, no event, no commit."""
    assert w.status() == "Notified"
    assert w.repository.closure(REVIEW_ID) is None
    assert w.events(CLOSURE_PENDING, REVIEW_CLOSED) == []
    assert w.svn.commits == []


def _pending(w: World) -> None:
    """After the freeze, a 4a failure: "Closure pending", the outcome kept."""
    assert w.status() == "Closure pending"
    record = w.repository.closure(REVIEW_ID)
    assert record is not None
    assert record.status == ReviewPackageStatus.CLOSURE_PENDING
    assert record.revision is None
    assert len(w.events(CLOSURE_PENDING)) == 1
    assert w.events(REVIEW_CLOSED) == []


def test_close_main_flow_retains_the_evidence_and_closes(world: World) -> None:
    """UC-CLS-close-review main, steps 1-5."""
    world.assess_all()

    response = world.close(final_status="pass")

    assert response.status_code == 200, response.json()
    data = response.json()["data"]
    assert data["status"] == "Closed"
    assert data["final_status"] == "pass"
    assert data["disposition"] is None
    assert data["closed_by"] == CLOSER
    assert data["requested_at_utc"] == "2027-02-10T16:02:11Z"
    assert data["closed_at_utc"] == "2027-02-10T16:02:13Z"
    assert data["findings_summary"] == {
        "counts": {"open": 0, "concurred": 0, "disputed": 0},
        "findings": [],
    }
    assert len(world.svn.commits) == 1
    commit = world.svn.commits[0]
    assert commit.folder == f"reviews/{TICKET}"
    assert commit.message == f"Close review {REVIEW_ID} for {TICKET}"
    assert list(commit.files) == [
        CHECKLIST_FILE,
        RECORD_FILE,
        f"{TICKET}-shared-tools.diff",
        f"{TICKET}-alpha-code.diff",
        f"{TICKET}-alpha-tests.diff",
    ]
    assert data["folder"] == f"reviews/{TICKET}"
    assert data["folder_link"] == f"https://svn.example.invalid/repo/reviews/{TICKET}"
    assert data["revision"] == commit.revision
    assert data["files"] == list(commit.files)
    assert world.status() == "Closed"
    pending, closed = world.events(CLOSURE_PENDING, REVIEW_CLOSED)
    assert (pending.action, pending.actor_identity, pending.result) == (
        CLOSURE_PENDING,
        CLOSER,
        "pass",
    )
    assert pending.occurred_at_utc == REQUESTED_AT
    assert (closed.action, closed.actor_identity, closed.result) == (
        REVIEW_CLOSED,
        CLOSER,
        f"pass r{commit.revision}",
    )
    assert closed.occurred_at_utc == ATTEMPT_AT
    assert world.client.get(CLOSE).json()["data"] == data


def test_the_committed_documents_hold_the_answers_and_outcome(world: World) -> None:
    """POST-2: the commit alone holds the final record."""
    world.assess_all()
    world.close(final_status="pass")

    files = world.svn.commits[0].files
    row = _rows(files[CHECKLIST_FILE], "Alpha")[0]
    assert row[5:17] == [REVIEWER, "2027-02-10", *["Y"] * 10]
    texts = [p.text for p in _document(files[RECORD_FILE]).paragraphs]
    assert texts[texts.index("Notes") + 1] == (
        f"Final review outcome: pass. Closed by {CLOSER} on 2027-02-10."
    )


@pytest.mark.parametrize(
    ("setup", "blocking"),
    [
        ("unassessed", "alpha: unassessed"),
        ("in progress", "alpha: in progress"),
        ("deferred", "alpha: deferred"),
        ("several", "alpha: assessed by several Reviewers"),
    ],
)
def test_close_2a_an_unresolved_section_blocks_closure(
    world: World, setup: str, blocking: str
) -> None:
    """Close 2a: named, and nothing changes (2a1)."""
    world.assess("shared")
    if setup == "in progress":
        world.assess("alpha", result=None)
    elif setup == "deferred":
        world.assess("alpha", result="deferred", reason="Waiting on a rebuild.")
    elif setup == "several":
        world.assess("alpha")
        world.assess("alpha", reviewer="Synthetic Reviewer 2")
    events_before = world.repository.audit_events()

    response = world.close(final_status="pass")

    assert _error(response, 409, "CLOSURE_SECTIONS_INCOMPLETE") == blocking
    _unchanged(world)
    assert world.repository.audit_events() == events_before


@pytest.mark.parametrize(
    ("position", "body"),
    [
        (None, {"final_status": "pass", "disposition": "Accepted."}),
        ("dispute", {"final_status": "pass", "disposition": "Accepted."}),
        (None, {"final_status": "closed-with-findings"}),
        (None, {"final_status": "closed-with-findings", "disposition": "   "}),
        (None, {"final_status": "accepted"}),
        (None, {}),
    ],
)
def test_close_3a_refuses_an_outcome_the_findings_do_not_allow(
    world: World, position: str | None, body: dict[str, Any]
) -> None:
    """Close 3a: pass, or no disposition, while a finding is open or disputed."""
    world.assess_all()
    world.finding(position)

    _error(world.close(**body), 422, "CLOSURE_INVALID")

    _unchanged(world)


@pytest.mark.parametrize("final_status", ["closed-with-findings", "fail"])
def test_close_3a_with_a_disposition_closes_and_records_the_findings(
    world: World, final_status: str
) -> None:
    """3a1 and 3a2: closed with formal disposition, each finding with its status."""
    world.assess_all()
    world.finding("concur")
    world.finding("dispute")

    response = world.close(final_status=final_status, disposition=" F-2 accepted. ")

    assert response.status_code == 200, response.json()
    data = response.json()["data"]
    assert data["disposition"] == "F-2 accepted."
    assert data["findings_summary"] == {
        "counts": {"open": 0, "concurred": 1, "disputed": 1},
        "findings": [
            {
                "finding_id": "F-1",
                "platform": "alpha",
                "resolution_status": "concurred",
                "author_position": "concur",
            },
            {
                "finding_id": "F-2",
                "platform": "alpha",
                "resolution_status": "disputed",
                "author_position": "dispute",
            },
        ],
    }
    rows = _findings_rows(_document(world.svn.commits[0].files[RECORD_FILE]))
    assert rows[0][1].endswith("Status: concurred. Author: concur.")
    assert rows[1][1].endswith("Status: disputed. Author: dispute.")


def test_close_3a_a_concurred_finding_allows_pass_without_disposition(
    world: World,
) -> None:
    """``concurred`` counts as addressed (OI-69, provisional)."""
    world.assess_all()
    world.finding("concur")

    assert world.close(final_status="pass").status_code == 200


def _drop_label(path: str, kind: str) -> None:
    """Remove one closure label from a template copy."""
    if kind == "Reviewer":
        workbook = load_workbook(path)
        for title in workbook.sheetnames:
            if title.startswith("Review Data - "):
                workbook[title]["F5"].value = None
        workbook.save(path)
        return
    document = docx.Document(path)
    if kind == "Notes":
        for paragraph in document.paragraphs:
            if paragraph.text == "Notes":
                paragraph.text = "Remarks"
    else:
        for table in document.tables:
            if table.rows[0].cells[0].text == "#":
                table.rows[0].cells[0].text = "No."
    document.save(path)


@pytest.mark.parametrize(
    ("failure", "status", "code"),
    [
        ("svn down", 503, "SVN_UNAVAILABLE"),
        ("svn refuses", 502, "SVN_COMMIT_FAILED"),
        ("record template missing", 503, "EXPORT_TEMPLATE_UNAVAILABLE"),
        ("Notes", 503, "EXPORT_TEMPLATE_UNAVAILABLE"),
        ("findings header", 503, "EXPORT_TEMPLATE_UNAVAILABLE"),
        ("Reviewer", 503, "EXPORT_TEMPLATE_UNAVAILABLE"),
        ("writer raises", 500, "EXPORT_GENERATION_FAILED"),
    ],
)
def test_close_4a_leaves_closure_pending_and_a_retry_closes(
    world: World,
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
    status: int,
    code: str,
) -> None:
    """Close 4a and retry: the outcome is kept; a retry with no body finishes it."""
    world.assess_all()
    world.finding("dispute")
    good_svn, good_settings = world.svn, world.settings
    checklist, record = good_settings.checklist_template, good_settings.record_template
    assert checklist and record
    path = checklist if failure == "Reviewer" else record
    original = Path(path).read_bytes()
    if failure == "svn down":
        world.svn = FakeSvnAdapter(branches={}, fail_on={"commit_files"})
    elif failure == "svn refuses":
        world.svn = FakeSvnAdapter(branches={}, refuse_on={"commit_files"})
    elif failure == "record template missing":
        world.settings = ExportSettings(checklist, "missing.docx")
    elif failure == "writer raises":

        def broken(*_: Any, **__: Any) -> bytes:
            """Fail as a writer bug would."""
            raise RuntimeError("synthetic writer failure")

        monkeypatch.setattr(export_module.RecordWriter, "write", broken)
    else:
        _drop_label(path, failure)

    response = world.close(final_status="fail", disposition="Fix in TKT-1044.")

    _error(response, status, code)
    _pending(world)
    world.svn, world.settings = good_svn, good_settings
    monkeypatch.undo()
    Path(path).write_bytes(original)
    retried = world.retry()
    assert retried.status_code == 200, retried.json()
    assert retried.json()["data"]["final_status"] == "fail"
    assert world.status() == "Closed"
    assert len(world.events(REVIEW_CLOSED)) == 1
    document = _document(world.svn.commits[-1].files[RECORD_FILE])
    texts = [p.text for p in document.paragraphs]
    assert "Disposition: Fix in TKT-1044." in texts[texts.index("Notes") + 1]


def test_close_refused_before_the_freeze_when_export_data_is_missing(
    world: World,
) -> None:
    """Export's data checks first: a Changed File without a Revision."""
    world.assess_all()
    package = world.repository.get(REVIEW_ID)
    assert package is not None
    missing = [MissingMaterial(path=SHARED_FILE, missing="revision")]
    world.repository.save(package.model_copy(update={"missing": missing}))

    _error(world.close(final_status="pass"), 409, "EXPORT_INCOMPLETE")

    _unchanged(world)


@pytest.mark.parametrize("change", ["finding recorded", "section result changed"])
def test_close_refused_as_stale_when_the_page_is_out_of_date(
    world: World, change: str
) -> None:
    """Section 8.2.8: what the page showed differs from what is stored."""
    world.assess_all()
    seen = world.seen()
    if change == "finding recorded":
        world.finding()
    else:
        world.assess("alpha", result="fail")

    response = world.close(seen=seen, final_status="fail", disposition="x")

    _error(response, 409, "CLOSURE_STALE")
    _unchanged(world)


def test_close_refused_when_no_template_is_configured(world: World) -> None:
    """The Checklist Items cannot be read: the review stays "Notified"."""
    world.assess_all()
    seen = world.seen()
    world.settings = ExportSettings()

    response = world.close(seen=seen, final_status="pass")

    _error(response, 503, "REVIEW_TEMPLATE_UNAVAILABLE")
    _unchanged(world)


def test_close_refused_for_a_package_with_no_review_sections(world: World) -> None:
    """Never closed with nothing assessed (BR-reviewer-assessment-based-on-checklist)."""
    package = world.repository.get(REVIEW_ID)
    assert package is not None
    world.repository.save(package.model_copy(update={"review_checklist": None}))

    response = world.close(final_status="pass")

    assert _error(response, 409, "CLOSURE_SECTIONS_INCOMPLETE") == "no Review Sections"
    _unchanged(world)


def test_a_pass_whose_template_gained_an_item_reads_in_progress(world: World) -> None:
    """Completeness is judged against the template's current Checklist Items."""
    world.assess_all()
    assert world.settings.checklist_template is not None
    workbook = load_workbook(world.settings.checklist_template)
    for title in workbook.sheetnames:
        if title.startswith("Review Data - "):
            workbook[title].cell(6, 17).value = "A new synthetic item"
    workbook.save(world.settings.checklist_template)

    response = world.close(final_status="pass")

    message = _error(response, 409, "CLOSURE_SECTIONS_INCOMPLETE")
    assert message == "shared: in progress; alpha: in progress"
    _unchanged(world)


class SlowSvn(FakeSvnAdapter):
    """Holds each commit long enough for a second retry to reach the lock."""

    def commit_files(self, *args: Any, **kwargs: Any) -> str:
        """Commit after a pause."""
        time.sleep(0.3)
        return super().commit_files(*args, **kwargs)


def _closure_service(w: World) -> ClosureService:
    """The service as the route builds it, for calls from two threads."""
    templates = TemplateStore(w.settings)
    return ClosureService(
        w.repository,
        ExportService(w.repository, templates, w.svn, w.settings.prefix),
        ChecklistCriteria(templates),
        w.clock,
    )


def test_close_two_retries_at_once_give_one_commit(world: World) -> None:
    """Close, concurrency: one commit, one event, and the second refused; a retrier
    is the event's actor while closed_by stays the person who captured it."""
    world.assess_all()
    world.svn = FakeSvnAdapter(branches={}, fail_on={"commit_files"})
    _error(world.close(final_status="pass"), 503, "SVN_UNAVAILABLE")
    world.svn = SlowSvn(branches={})
    outcomes: list[Any] = []

    def retry() -> None:
        """Retry as another person, keeping the record or the error code."""
        try:
            service = _closure_service(world)
            outcomes.append(
                service.close(REVIEW_ID, "Synthetic Moderator", CloseRequest())
            )
        except AppError as exc:
            outcomes.append(exc.code)

    threads = [threading.Thread(target=retry) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(world.svn.commits) == 1
    assert "REVIEW_NOT_CLOSABLE" in outcomes
    record = next(o for o in outcomes if isinstance(o, ClosureRecord))
    assert record.closed_by == CLOSER
    (closed,) = world.events(REVIEW_CLOSED)
    assert closed.actor_identity == "Synthetic Moderator"


@pytest.mark.parametrize(
    "body",
    [
        {"final_status": "pass"},
        {"final_status": "fail", "disposition": "Something else."},
        {"disposition": "Fix in TKT-1044."},
    ],
)
def test_close_a_retry_cannot_change_the_outcome(
    world: World, body: dict[str, Any]
) -> None:
    """Close, outcome fixed: nothing changes."""
    world.assess_all()
    world.svn = FakeSvnAdapter(branches={}, fail_on={"commit_files"})
    world.close(final_status="fail", disposition="Fix in TKT-1044.")
    world.svn = FakeSvnAdapter(branches={})

    _error(world.retry(**body), 409, "CLOSURE_OUTCOME_FIXED")

    _pending(world)
    assert world.svn.commits == []


def test_close_a_retry_with_the_same_outcome_is_accepted(world: World) -> None:
    """The same body as captured, trimmed alike, is a retry."""
    world.assess_all()
    world.svn = FakeSvnAdapter(branches={}, fail_on={"commit_files"})
    world.close(final_status="fail", disposition="Fix in TKT-1044.")
    world.svn = FakeSvnAdapter(branches={})

    response = world.retry(final_status="fail", disposition=" Fix in TKT-1044. ")

    assert response.status_code == 200, response.json()


@pytest.mark.parametrize("state", ["Closure pending", "Closed"])
def test_close_freeze_refuses_every_assessment_and_finding_write(
    world: World, state: str
) -> None:
    """Close, freeze: ass.md's writes need "Notified"."""
    world.assess_all()
    finding = world.finding()
    if state == "Closure pending":
        world.svn = FakeSvnAdapter(branches={}, fail_on={"commit_files"})
    world.close(final_status="fail", disposition="x")
    assert world.status() == state
    findings = f"{BASE}/findings"

    writes = [
        world.client.put(
            f"{BASE}/review-sections/alpha/assessment", json={"files": [], "version": 1}
        ),
        world.client.post(findings, json={"platform": "alpha", "description": "x"}),
        world.client.patch(
            f"{findings}/{finding}", json={"description": "y", "version": 1}
        ),
        world.client.put(
            f"{findings}/{finding}/author-response",
            json={"position": "concur", "text": "ok", "version": 1},
        ),
    ]

    for response in writes:
        _error(response, 409, "REVIEW_NOT_OPEN_FOR_ASSESSMENT")


def test_close_removes_only_stale_diffs(world: World) -> None:
    """Close, stale Diffs: one commit removes the beta Diff and keeps the others."""
    folder = f"reviews/{TICKET}"
    world.svn.folders[folder] = {
        f"{TICKET}-beta-tests.diff": b"old",
        f"{TICKET}-notes-v2.diff": b"n",
        "notes.txt": b"t",
    }
    world.assess_all()

    assert world.close(final_status="pass").status_code == 200

    (commit,) = world.svn.commits
    assert commit.removed == (f"{TICKET}-beta-tests.diff",)
    listed = world.svn.list_files(folder)
    assert f"{TICKET}-beta-tests.diff" not in listed
    assert {f"{TICKET}-notes-v2.diff", "notes.txt"} <= set(listed)


class ChangingFolder(FakeSvnAdapter):
    """Lists a stale Diff that is gone by the time of the commit, once."""

    def list_files(self, folder: str) -> list[str]:
        """The first listing names a file someone has since removed."""
        listed = super().list_files(folder)
        if self.calls.count("list_files") == 1:
            return [*listed, f"{TICKET}-beta-tests.diff"]
        return listed


def test_close_a_folder_that_changes_before_the_commit_is_4a_and_a_retry_works(
    world: World,
) -> None:
    """The listing is stale, so svnmucc fails the removal; the retry lists again."""
    world.svn = ChangingFolder(branches={})
    world.assess_all()

    _error(world.close(final_status="pass"), 503, "SVN_UNAVAILABLE")
    _pending(world)

    assert world.retry().status_code == 200
    assert world.svn.commits[-1].removed == ()


@pytest.mark.parametrize("status", ["Materials assembled", "In preparation"])
def test_close_a_review_not_notified_is_not_closable(world: World, status: str) -> None:
    """Close, not closable: named in the message."""
    package = world.repository.get(REVIEW_ID)
    assert package is not None
    world.repository.save(package.model_copy(update={"status": status}))

    message = _error(world.close(final_status="pass"), 409, "REVIEW_NOT_CLOSABLE")

    assert status in message
    assert world.repository.closure(REVIEW_ID) is None


def test_close_a_closed_review_is_not_closable(world: World) -> None:
    """Closing again, with or without a body, changes nothing."""
    world.assess_all()
    world.close(final_status="pass")

    assert "Closed" in _error(world.retry(), 409, "REVIEW_NOT_CLOSABLE")
    assert len(world.svn.commits) == 1


def test_close_unknown_package_and_closure_never_started(world: World) -> None:
    """Unknown id is 404; GET before any closure is CLOSURE_NOT_FOUND."""
    unknown = "/api/v1/review-packages/rev-none/closure"
    _error(world.client.post(unknown), 404, "REVIEW_PACKAGE_NOT_FOUND")
    _error(world.client.get(unknown), 404, "REVIEW_PACKAGE_NOT_FOUND")
    _error(world.client.get(CLOSE), 404, "CLOSURE_NOT_FOUND")


def test_get_closure_returns_a_pending_record(world: World) -> None:
    """GET /closure: the record while pending, with the commit's fields null."""
    world.assess_all()
    world.svn = FakeSvnAdapter(branches={}, fail_on={"commit_files"})
    world.close(final_status="pass")

    data = world.client.get(CLOSE).json()["data"]

    assert data["status"] == "Closure pending"
    fields = ("closed_at_utc", "folder", "folder_link", "revision", "files")
    assert [data[k] for k in fields] == [None] * 5


@pytest.mark.parametrize("state", ["Closure pending", "Closed"])
def test_close_plain_export_is_refused_after_closure(world: World, state: str) -> None:
    """Plain export never replaces closure's documents."""
    world.assess_all()
    if state == "Closure pending":
        world.svn = FakeSvnAdapter(branches={}, fail_on={"commit_files"})
    world.close(final_status="pass")
    commits = len(world.svn.commits)

    _error(world.client.post(f"{BASE}/export"), 409, "REVIEW_PACKAGE_NOT_EXPORTABLE")

    assert len(world.svn.commits) == commits


def test_the_closure_log_line_has_no_disposition_or_finding_text(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    """One line per attempt; never the disposition or descriptions (8.2.7)."""
    world.assess_all()
    world.finding("dispute")
    caplog.set_level(logging.INFO, logger="app.cls.closure")

    world.close(final_status="fail", disposition="Confidential disposition.")

    lines = [r.getMessage() for r in caplog.records if r.name == "app.cls.closure"]
    assert len(lines) == 1
    assert "outcome=closed" in lines[0]
    assert "Confidential" not in lines[0]
    assert "Synthetic." not in lines[0]
