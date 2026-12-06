"""Each Platform tab's Checklist Item names, read from the configured Review Checklist
template at request time (design/ass.md, Key decisions).

The tab and the header row are found as the export finds them (design/cls.md): the one
tab whose name ends in `` - <Platform>`` and the row whose column A reads ``Filename``,
trimmed and ignoring case. On that row, the merged ``Compliance Check`` heading spans
the Checklist Item columns, and the item names are the cells directly below it. No tab
name or item name is written here (``CO-public-repository``, ``OI-44``). Anything else
is PRE-3: answers are keyed by item name, so nothing is read from a guessed cell.
"""

from typing import Any

from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet

from app.ass.errors import ReviewTemplateUnavailable
from app.cls.errors import ExportTemplateUnavailable
from app.cls.templates import TemplateStore
from app.rev.models import Platform

FILENAME = "Filename"
COMPLIANCE_CHECK = "Compliance Check"


def _same(value: Any, label: str) -> bool:
    """Compare a workbook cell to a label after trimming and case folding."""
    return isinstance(value, str) and value.strip().casefold() == label.casefold()


def _count(found: list[Any]) -> str:
    """Describe a failed uniqueness check for a template label."""
    return "no" if not found else "more than one"


class ChecklistCriteria:
    """One per request: the template is opened once, on first use."""

    def __init__(self, templates: TemplateStore) -> None:
        """Use the shared template store to read Review Checklist criteria."""
        self._templates = templates
        self._workbook: Workbook | None = None
        self._items: dict[Platform, list[str]] = {}

    def items(self, platform: Platform) -> list[str]:
        """The tab's Checklist Item names, trimmed, in template order."""
        if platform not in self._items:
            self._items[platform] = _items(self._tab(platform), platform)
        return list(self._items[platform])

    def _tab(self, platform: Platform) -> Worksheet:
        """Find the unique worksheet for the requested Platform."""
        if self._workbook is None:
            try:
                self._workbook = self._templates.checklist()
            except ExportTemplateUnavailable as exc:
                raise ReviewTemplateUnavailable(exc.message) from None
        suffix = f" - {platform.value}"
        tabs = [
            sheet
            for sheet in self._workbook.worksheets
            if sheet.title.strip().casefold().endswith(suffix)
        ]
        if len(tabs) != 1:
            raise ReviewTemplateUnavailable.because(
                f"has {_count(tabs)} tab for the {platform.value} Platform"
            )
        return tabs[0]


def _items(sheet: Worksheet, platform: Platform) -> list[str]:
    """Read item names from the columns under the merged compliance heading."""
    return [name for name, _ in item_columns(sheet, platform)]


def item_columns(sheet: Worksheet, platform: Platform) -> list[tuple[str, int]]:
    """Each Checklist Item name, trimmed, with its column number, in template order.

    The one lookup of the items, shared by assessment and by closure's checklist
    (design/cls.md, Closure fields), so an answer is written under the column it was
    answered against.
    """
    where = f"on its {platform.value} tab"
    header_rows = [
        cell.row
        for (cell,) in sheet.iter_rows(min_col=1, max_col=1)
        if _same(cell.value, FILENAME)
    ]
    if len(header_rows) != 1:
        raise ReviewTemplateUnavailable.because(
            f'has {_count(header_rows)} "{FILENAME}" label {where}'
        )
    header_row = int(header_rows[0])

    headings = [
        cell
        for (cell,) in sheet.iter_cols(min_row=header_row, max_row=header_row)
        if _same(cell.value, COMPLIANCE_CHECK)
    ]
    if len(headings) != 1:
        raise ReviewTemplateUnavailable.because(
            f'has {_count(headings)} "{COMPLIANCE_CHECK}" heading {where}'
        )
    heading = headings[0]
    spans = [
        r
        for r in sheet.merged_cells.ranges
        if r.min_row == heading.row and r.min_col == heading.column
    ]
    if len(spans) != 1:
        raise ReviewTemplateUnavailable.because(
            f'has a "{COMPLIANCE_CHECK}" heading that spans no columns {where}'
        )
    span = spans[0]

    columns: list[tuple[str, int]] = []
    for column in range(span.min_col, span.max_col + 1):
        value = sheet.cell(span.max_row + 1, column).value
        name = "" if value is None else str(value).strip()
        if not name:
            raise ReviewTemplateUnavailable.because(
                f"has an empty Checklist Item {where}"
            )
        columns.append((name, column))

    folded = [name.casefold() for name, _ in columns]
    if len(set(folded)) != len(folded):
        raise ReviewTemplateUnavailable.because(
            f"has two Checklist Items with the same name {where}"
        )
    return columns
