"""Fills the Review Checklist (design/cls.md, Field mapping, Review Checklist).

Cells are found by their labels, never by fixed positions, and a label found zero
times or more than once is 2b: nothing is written to a guessed cell (OI-41).
"""

from collections.abc import Callable
from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet

from app.ass.criteria import item_columns
from app.ass.models import SectionAssessment
from app.cls.closure_models import ClosureContent
from app.cls.errors import CHECKLIST_TEMPLATE, ExportTemplateUnavailable
from app.rev.models import Category, Platform, ReviewPackage

SVN_REPOSITORY = "SVN Repository:"
JENKINS_TEST_BUILD = "Jenkins test build:"
FILENAME = "Filename"
# Closure's columns, found by their header-row labels (design/cls.md, Closure fields).
REVIEWER = "Reviewer"
REVIEW_DATE = "Review Date"
REVIEWER_COMMENTS = "Reviewer Comments"

# Columns of a file row; B and F onward stay blank (3a4, BR-author-owns-change-rationale).
FILE_NAME, REPOSITORY_LINK, REVISION, LAST_AUTHOR = 1, 3, 4, 5
VALUE = 2  # the cell right of a column-A label


def _same(value: Any, label: str) -> bool:
    """Compare a worksheet value to a normalized template label."""
    return isinstance(value, str) and value.strip().casefold() == label.casefold()


def _count(found: list[Any]) -> str:
    """Describe a template lookup with zero or multiple matches."""
    return "no" if not found else "more than one"


def _tab(workbook: Workbook, platform: Platform) -> Worksheet:
    """The one tab whose name ends in `` - <Platform>``, ignoring case."""
    suffix = f" - {platform.value}"
    tabs = [
        sheet
        for sheet in workbook.worksheets
        if sheet.title.strip().casefold().endswith(suffix)
    ]
    if len(tabs) != 1:
        raise ExportTemplateUnavailable(
            CHECKLIST_TEMPLATE,
            f"has {_count(tabs)} tab for the {platform.value} Platform",
        )
    return tabs[0]


def _row(sheet: Worksheet, label: str, platform: Platform) -> int:
    """The row whose column A reads ``label``, trimmed and ignoring case."""
    rows = [
        cell.row
        for (cell,) in sheet.iter_rows(min_col=1, max_col=1)
        if _same(cell.value, label)
    ]
    if len(rows) != 1:
        raise ExportTemplateUnavailable(
            CHECKLIST_TEMPLATE,
            f'has {_count(rows)} "{label}" label on its {platform.value} tab',
        )
    return int(rows[0])


def _column(sheet: Worksheet, header_row: int, label: str, platform: Platform) -> int:
    """The column whose header-row cell reads ``label``, trimmed and ignoring case."""
    columns = [
        cell.column
        for (cell,) in sheet.iter_cols(min_row=header_row, max_row=header_row)
        if _same(cell.value, label)
    ]
    if len(columns) != 1:
        raise ExportTemplateUnavailable(
            CHECKLIST_TEMPLATE,
            f'has {_count(columns)} "{label}" column on its {platform.value} tab',
        )
    return int(columns[0])


def preselected_build_text(package: ReviewPackage) -> str:
    """The preselected Jenkins Build as ``#<number> <name> (<result>)``."""
    build = next(
        b for b in package.jenkins_builds if b.build_number == package.preselected_build
    )
    return f"#{build.build_number} {build.name} ({build.result})"


class ChecklistWriter:
    """Render Review Package evidence into the Excel Review Checklist template."""

    def __init__(self, repository_link: Callable[[str], str]) -> None:
        """Use the SVN adapter's link builder for branch-root references."""
        self._link = repository_link

    def write(
        self,
        package: ReviewPackage,
        workbook: Workbook,
        closure: ClosureContent | None = None,
    ) -> bytes:
        """Fill the supplied workbook in place and return its XLSX bytes. With a
        closure, each file row also gets its section's Reviewer, Review Date,
        answers, and comment; without one, the output is export's."""
        for platform in Platform:
            self._fill_tab(package, _tab(workbook, platform), platform, closure)
        out = BytesIO()
        workbook.save(out)
        return out.getvalue()

    def _fill_tab(
        self,
        package: ReviewPackage,
        sheet: Worksheet,
        platform: Platform,
        closure: ClosureContent | None,
    ) -> None:
        """Validate the Platform tab and populate its evidence and Changed File rows."""
        repository_row = _row(sheet, SVN_REPOSITORY, platform)
        build_row = _row(sheet, JENKINS_TEST_BUILD, platform)
        header_row = _row(sheet, FILENAME, platform)
        first_file_row = header_row + 2
        # Every tab's closure labels are checked, as export checks B1 and B3.
        columns = _ClosureColumns.find(sheet, header_row, platform) if closure else None

        diffs = [d for d in package.diffs if d.platform == platform]
        if not diffs:
            return  # an untouched Platform's tab keeps its headings, blank (OI-44)

        # B1: each branch root the tab's Diffs touch, in code, tools, tests order.
        categories = [c for c in Category if any(d.category == c for d in diffs)]
        sheet.cell(repository_row, VALUE).value = "\n".join(
            self._link(f"{c.value}/{platform.value}/branches/{package.svn_branch}")
            for c in categories
        )
        # B3: the preselected Jenkins Build.
        sheet.cell(build_row, VALUE).value = preselected_build_text(package)

        # One row per Changed File of this Platform's Diffs, in path order, so the
        # checklist lists exactly the Diffs' files (BR-diff-checklist-match).
        files = sorted(
            (f for d in diffs for f in d.changed_files), key=lambda f: f.path
        )
        assessment = (
            _section_assessment(closure, platform) if closure is not None else None
        )
        for row, changed in enumerate(files, start=first_file_row):
            sheet.cell(row, FILE_NAME).value = changed.path.rsplit("/", 1)[-1]
            sheet.cell(row, REPOSITORY_LINK).value = changed.repository_link
            sheet.cell(row, REVISION).value = changed.revision
            sheet.cell(row, LAST_AUTHOR).value = changed.last_author
            if columns is not None and assessment is not None:
                columns.fill(sheet, row, assessment, changed.path)


def _section_assessment(
    closure: ClosureContent, platform: Platform
) -> SectionAssessment | None:
    """The section's one Section Assessment; closure's 2a check allows only one."""
    return next((a for a in closure.assessments if a.platform == platform), None)


class _ClosureColumns:
    """Where closure writes on one tab; Author Response onward stays blank."""

    def __init__(
        self, reviewer: int, date: int, comments: int, items: list[tuple[str, int]]
    ) -> None:
        """Keep the closure columns found on one tab."""
        self.reviewer = reviewer
        self.date = date
        self.comments = comments
        self.items = items

    @classmethod
    def find(
        cls, sheet: Worksheet, header_row: int, platform: Platform
    ) -> "_ClosureColumns":
        """Find each column by its label; the Checklist Items as ChecklistCriteria
        finds them (design/ass.md), so an answer lands under the item it answered."""
        return cls(
            _column(sheet, header_row, REVIEWER, platform),
            _column(sheet, header_row, REVIEW_DATE, platform),
            _column(sheet, header_row, REVIEWER_COMMENTS, platform),
            item_columns(sheet, platform),
        )

    def fill(
        self, sheet: Worksheet, row: int, assessment: SectionAssessment, path: str
    ) -> None:
        """Write the assessment's answers and comment for the file the row lists."""
        # Imported here: record.py imports this module (preselected_build_text).
        from app.cls.record import organization_date

        sheet.cell(row, self.reviewer).value = assessment.reviewer_identity
        sheet.cell(row, self.date).value = organization_date(assessment.updated_at_utc)
        entry = next((f for f in assessment.files if f.path == path), None)
        answers = (
            {name.casefold(): a.value for name, a in entry.answers.items()}
            if entry
            else {}
        )
        # Answers to items no longer in the template are not written (design/cls.md).
        for name, column in self.items:
            sheet.cell(row, column).value = answers.get(name.casefold())
        sheet.cell(row, self.comments).value = entry.comment if entry else None
