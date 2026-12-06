"""Fills the Review Checklist (design/cls.md, Field mapping, Review Checklist).

Cells are found by their labels, never by fixed positions, and a label found zero
times or more than once is 2b: nothing is written to a guessed cell (OI-41).
"""

from collections.abc import Callable
from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet

from app.cls.errors import CHECKLIST_TEMPLATE, ExportTemplateUnavailable
from app.rev.models import Category, Platform, ReviewPackage

SVN_REPOSITORY = "SVN Repository:"
JENKINS_TEST_BUILD = "Jenkins test build:"
FILENAME = "Filename"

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

    def write(self, package: ReviewPackage, workbook: Workbook) -> bytes:
        """Fill the supplied workbook in place and return its XLSX bytes."""
        for platform in Platform:
            self._fill_tab(package, _tab(workbook, platform), platform)
        out = BytesIO()
        workbook.save(out)
        return out.getvalue()

    def _fill_tab(
        self, package: ReviewPackage, sheet: Worksheet, platform: Platform
    ) -> None:
        """Validate the Platform tab and populate its evidence and Changed File rows."""
        repository_row = _row(sheet, SVN_REPOSITORY, platform)
        build_row = _row(sheet, JENKINS_TEST_BUILD, platform)
        first_file_row = _row(sheet, FILENAME, platform) + 2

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
        for row, changed in enumerate(files, start=first_file_row):
            sheet.cell(row, FILE_NAME).value = changed.path.rsplit("/", 1)[-1]
            sheet.cell(row, REPOSITORY_LINK).value = changed.repository_link
            sheet.cell(row, REVISION).value = changed.revision
            sheet.cell(row, LAST_AUTHOR).value = changed.last_author
