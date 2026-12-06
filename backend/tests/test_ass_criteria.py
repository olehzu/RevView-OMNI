"""Step 2's Checklist Item lookup, and the assessment store (design/ass.md, Tests).

The template is the sandbox script's synthetic look-alike (section 8.2.10); each test
edits its own copy.
"""

import subprocess
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest
from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet

from app.ass.criteria import ChecklistCriteria
from app.ass.errors import ReviewTemplateUnavailable
from app.ass.models import FileAssessment, SectionAssessment
from app.cls.settings import ExportSettings
from app.cls.templates import TemplateStore
from app.rev.models import AuditEvent, Platform, ReviewPackage, ReviewPackageStatus
from app.rev.repository import AssessmentSave, ReviewPackageRepository

CREATE_TEMPLATES = (
    Path(__file__).resolve().parents[2]
    / "sandbox"
    / "templates"
    / "create_templates.py"
)
CHECKLIST = "synthetic-review-checklist.xlsx"
FIRST_TWO = ["Traces to ticket", "Does what is asked"]


@pytest.fixture(scope="session")
def template_source(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Create the synthetic template fixture used by this module."""
    out = tmp_path_factory.mktemp("templates")
    subprocess.run(
        [sys.executable, str(CREATE_TEMPLATES), "--out", str(out)],
        check=True,
        capture_output=True,
    )
    return out / CHECKLIST


Edit = Callable[[Callable[[Worksheet], None]], ChecklistCriteria]


@pytest.fixture
def edited(template_source: Path, tmp_path: Path) -> Edit:
    """Criteria over a copy of the template with ``change`` applied to its alpha tab."""

    def make(change: Callable[[Worksheet], None]) -> ChecklistCriteria:
        """Copy, mutate, and save a workbook for the criteria scenario."""
        book = load_workbook(template_source)
        change(book["Review Data - Alpha"])
        path = tmp_path / CHECKLIST
        book.save(path)
        return ChecklistCriteria(
            TemplateStore(ExportSettings(checklist_template=str(path)))
        )

    return make


def _criteria(path: Path | None) -> ChecklistCriteria:
    """Create a criteria reader for the supplied template path."""
    setting = None if path is None else str(path)
    return ChecklistCriteria(TemplateStore(ExportSettings(checklist_template=setting)))


def _unavailable(criteria: ChecklistCriteria, words: str) -> None:
    """Assert the criteria reader returns the expected safe template error."""
    with pytest.raises(ReviewTemplateUnavailable) as raised:
        criteria.items(Platform.ALPHA)
    assert raised.value.code == "REVIEW_TEMPLATE_UNAVAILABLE"
    assert raised.value.status_code == 503
    assert words in raised.value.message


def test_items_are_the_cells_under_the_merged_compliance_check_heading(
    template_source: Path,
):
    """Verify that items are the cells under the merged compliance check heading."""
    criteria = _criteria(template_source)
    for platform in Platform:
        items = criteria.items(platform)
        assert len(items) == 10
        assert items[:2] == FIRST_TWO


def test_the_tab_is_found_by_its_platform_suffix_ignoring_case(edited: Edit):
    """Verify that the tab is found by its platform suffix ignoring case."""

    def rename(sheet: Worksheet) -> None:
        """Change the capitalization of the Platform tab name."""
        sheet.title = "REVIEW DATA - ALPHA "

    assert edited(rename).items(Platform.ALPHA)[:2] == FIRST_TWO


def test_labels_match_trimmed_and_ignoring_case(edited: Edit):
    """Verify that labels match trimmed and ignoring case."""

    def respell(sheet: Worksheet) -> None:
        """Vary label casing and whitespace in the workbook."""
        sheet["A5"] = "  filename "
        sheet["H5"] = " COMPLIANCE check"
        sheet["H6"] = "  Traces to ticket  "

    assert edited(respell).items(Platform.ALPHA)[:2] == FIRST_TWO


def test_a_moved_header_row_still_works(edited: Edit):
    """Verify that a moved header row still works."""

    def insert_rows(sheet: Worksheet) -> None:
        """Move the compliance header and its merged range."""
        # Move the header by rewriting it lower down: openpyxl's insert_rows does not
        # move merged ranges, so build the same structure three rows further down.
        heading = [r for r in sheet.merged_cells.ranges if r.min_row == 5]
        for r in heading:
            sheet.unmerge_cells(str(r))
        names = [sheet.cell(6, c).value for c in range(8, 18)]
        for row in (5, 6):
            for column in range(1, 24):
                sheet.cell(row, column).value = None
        sheet["A8"] = "Filename"
        sheet["H8"] = "Compliance Check"
        sheet.merge_cells("H8:Q8")
        for offset, name in enumerate(names):
            sheet.cell(9, 8 + offset).value = name

    assert edited(insert_rows).items(Platform.ALPHA)[:2] == FIRST_TWO


def test_a_template_with_no_path_is_unavailable():
    """Verify that a template with no path is unavailable."""
    _unavailable(_criteria(None), "Review Checklist template is not configured")


def test_a_missing_template_file_is_unavailable_and_its_path_is_not_shown(
    tmp_path: Path,
):
    """Verify that a missing template file is unavailable and its path is not shown."""
    path = tmp_path / "secret-folder" / CHECKLIST
    with pytest.raises(ReviewTemplateUnavailable) as raised:
        _criteria(path).items(Platform.ALPHA)
    assert "is missing" in raised.value.message
    assert "secret-folder" not in raised.value.message


@pytest.mark.parametrize("title", ["Review Data - Gamma", "Other - Alpha"])
def test_no_tab_or_several_tabs_for_the_platform_is_unavailable(
    edited: Edit, title: str
):
    """Reject templates with zero or multiple tabs for the requested Platform."""

    def retitle(sheet: Worksheet) -> None:
        """Remove the matching title or create a second matching worksheet."""
        if title.endswith("Gamma"):
            sheet.title = title
        else:
            sheet.parent.copy_worksheet(sheet).title = title

    _unavailable(edited(retitle), "tab for the alpha Platform")


def test_a_missing_filename_label_is_unavailable(edited: Edit):
    """Verify that a missing filename label is unavailable."""

    def drop(sheet: Worksheet) -> None:
        """Clear the Filename label from its original cell."""
        sheet["A5"] = "File"

    _unavailable(edited(drop), 'no "Filename" label')


def test_a_repeated_filename_label_is_unavailable(edited: Edit):
    """Verify that a repeated filename label is unavailable."""

    def repeat(sheet: Worksheet) -> None:
        """Add a second Filename label to the data tab."""
        sheet["A40"] = "Filename"

    _unavailable(edited(repeat), 'more than one "Filename" label')


def test_a_missing_or_repeated_heading_is_unavailable(edited: Edit):
    """Verify that a missing or repeated heading is unavailable."""

    def drop(sheet: Worksheet) -> None:
        """Clear the compliance heading."""
        sheet["H5"] = "Checks"

    def repeat(sheet: Worksheet) -> None:
        """Duplicate the compliance heading."""
        sheet["X5"] = "Compliance Check"

    _unavailable(edited(drop), 'no "Compliance Check" heading')
    _unavailable(edited(repeat), 'more than one "Compliance Check" heading')


def test_an_unmerged_heading_is_unavailable(edited: Edit):
    """Verify that an unmerged heading is unavailable."""

    def unmerge(sheet: Worksheet) -> None:
        """Remove the merged range used to locate the item columns."""
        sheet.unmerge_cells("H5:Q5")
        sheet["H5"] = "Compliance Check"

    _unavailable(edited(unmerge), "spans no columns")


def test_an_empty_item_name_is_unavailable(edited: Edit):
    """Verify that an empty item name is unavailable."""

    def blank(sheet: Worksheet) -> None:
        """Clear a Checklist Item name."""
        sheet["J6"] = "   "

    _unavailable(edited(blank), "empty Checklist Item")


def test_two_items_with_the_same_name_are_unavailable(edited: Edit):
    """Verify that two items with the same name are unavailable."""

    def same(sheet: Worksheet) -> None:
        """Give two Checklist Item columns the same name."""
        sheet["I6"] = " traces TO ticket"

    _unavailable(edited(same), "same name")


# The assessment store (section 8.2.8).

NOW = datetime(2026, 12, 5, 18, 0, tzinfo=UTC)


def _assessment(version: int, reviewer: str = "Reviewer A") -> SectionAssessment:
    """Build an assessment snapshot with a chosen version and Reviewer."""
    return SectionAssessment(
        review_id="rev-9",
        platform=Platform.ALPHA,
        reviewer_identity=reviewer,
        result=None,
        reason=None,
        files=[FileAssessment(path="code/alpha/branches/b/x.c")],
        version=version,
        updated_at_utc=NOW,
    )


def _event(n: int) -> AuditEvent:
    """Build an audit event for a repository write."""
    return AuditEvent(
        event_id=f"evt-{n}",
        actor_identity="Reviewer A",
        action="section assessment saved",
        review_id="rev-9",
        result="alpha: in progress",
        occurred_at_utc=NOW,
    )


NOTIFIED = ReviewPackageStatus.NOTIFIED


def _store(status: ReviewPackageStatus = NOTIFIED) -> ReviewPackageRepository:
    """Seed a repository with a package in the requested status."""
    repository = ReviewPackageRepository()
    repository.save(
        ReviewPackage(review_id="rev-9", status=status, jira_ticket_key="SYN-9")
    )
    return repository


def test_save_assessment_inserts_it_with_its_event_and_refuses_a_stale_version():
    """Persist the assessment and audit event together and reject stale writes."""
    repository = _store()

    def save(version: int, event: int, expected: int) -> AssessmentSave:
        """Attempt the repository write with the supplied versions."""
        return repository.save_assessment(
            _assessment(version), _event(event), expected, open_status=NOTIFIED
        )

    assert save(1, 1, expected=0) == AssessmentSave.SAVED
    assert save(2, 2, expected=1) == AssessmentSave.SAVED
    # Stale: the stored version is 2. Nothing changes.
    assert save(3, 3, expected=1) == AssessmentSave.STALE
    assert save(1, 4, expected=0) == AssessmentSave.STALE

    assert [a.version for a in repository.assessments("rev-9")] == [2]
    assert [e.event_id for e in repository.audit_events()] == ["evt-1", "evt-2"]


def test_save_assessment_checks_the_status_in_the_same_lock_hold():
    """PRE-2 is checked again with the write, so nothing is saved after the package
    leaves "Notified" (closure's freeze, design/cls.md; section 8.2.8)."""
    repository = _store()
    assert (
        repository.save_assessment(_assessment(1), _event(1), 0, open_status=NOTIFIED)
        == AssessmentSave.SAVED
    )
    package = repository.get("rev-9")
    assert package is not None
    repository.save(
        package.model_copy(update={"status": ReviewPackageStatus.MATERIALS_ASSEMBLED})
    )

    outcome = repository.save_assessment(
        _assessment(2), _event(2), 1, open_status=NOTIFIED
    )

    assert outcome == AssessmentSave.NOT_OPEN
    assert [a.version for a in repository.assessments("rev-9")] == [1]
    assert [e.event_id for e in repository.audit_events()] == ["evt-1"]
    unknown = _assessment(1).model_copy(update={"review_id": "rev-none"})
    assert (
        repository.save_assessment(unknown, _event(3), 0, open_status=NOTIFIED)
        == AssessmentSave.NOT_OPEN
    )


def test_each_reviewer_has_their_own_assessment():
    """Verify that each Reviewer has their own assessment."""
    repository = _store()
    for n, reviewer in enumerate(["Reviewer A", "Reviewer B"], start=1):
        repository.save_assessment(
            _assessment(1, reviewer), _event(n), 0, open_status=NOTIFIED
        )

    assert {a.reviewer_identity for a in repository.assessments("rev-9")} == {
        "Reviewer A",
        "Reviewer B",
    }
    assert repository.assessments("rev-other") == []
