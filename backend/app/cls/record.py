"""Fills the Review Record (design/cls.md, Field mapping, Review Record).

Only the fields below are written; every other field, table, and checkbox stays as
the template has it (OI-41, OI-46). A field is the table row whose first cell reads
its label, trimmed and ignoring case; a label found zero times or more than once is
2b. A field the package holds no value for is left as the template has it, never
filled with a substitute.
"""

from collections.abc import Sequence
from datetime import datetime
from io import BytesIO
from zoneinfo import ZoneInfo

from docx.document import Document
from docx.table import _Row

from app.cls.checklist import preselected_build_text
from app.cls.errors import RECORD_TEMPLATE, ExportTemplateUnavailable
from app.rev.models import ReviewPackage

ITEM_UNDER_REVIEW = "Item under review"
JIRA_LINKED_ISSUE = "Jira Linked PR/CR Issue"
DATE_OPENED = "Date opened"
AUTHOR = "Author"
CHECKLIST_USED = "Checklist Used"
SUPPORTING_INPUTS = "Supporting inputs"
SVN_LINK = "SVN Link to Completed Review Package"

ORGANIZATION_TIME_ZONE = ZoneInfo("America/Chicago")
"""Dates are shown in the organization's time zone, Central Time (section 8.2.2)."""


def organization_date(moment: datetime) -> str:
    """The calendar date of a UTC instant in Central Time, as ``YYYY-MM-DD``."""
    return moment.astimezone(ORGANIZATION_TIME_ZONE).date().isoformat()


def _field_row(document: Document, label: str) -> _Row:
    """Locate the unique template row whose first cell matches the field label."""
    wanted = label.casefold()
    rows = [
        row
        for table in document.tables
        for row in table.rows
        if row.cells and row.cells[0].text.strip().casefold() == wanted
    ]
    if len(rows) != 1:
        count = "no" if not rows else "more than one"
        raise ExportTemplateUnavailable(RECORD_TEMPLATE, f'has {count} "{label}" field')
    return rows[0]


def _fill(document: Document, label: str, value: str | None) -> None:
    """Writes ``value`` in the first cell right of the label that is not part of the
    label cell when cells are merged. The label must be there even when ``value`` is
    ``None``, which leaves the cell as the template has it."""
    cells = _field_row(document, label).cells
    label_cell = cells[0]._tc
    target = next((c for c in cells if c._tc is not label_cell), None)
    if target is None:
        raise ExportTemplateUnavailable(
            RECORD_TEMPLATE, f'has no cell for the "{label}" value'
        )
    if value is not None:
        target.text = value


def _item_under_review(package: ReviewPackage) -> str | None:
    """Describe the Jira Ticket and SVN Branch when Jira context is available."""
    if package.jira_ticket is None:
        return None  # a seeded package holds no Jira Ticket context
    return (
        f"{package.jira_ticket_key}: {package.jira_ticket.title} "
        f"(branch {package.svn_branch})"
    )


class RecordWriter:
    """Render Review Package context and evidence references into the Word Review
    Record.
    """

    def write(
        self,
        package: ReviewPackage,
        document: Document,
        checklist_name: str,
        folder_link: str,
        diff_names: Sequence[str],
    ) -> bytes:
        """Fill the supplied document in place and return its DOCX bytes."""
        _fill(document, ITEM_UNDER_REVIEW, _item_under_review(package))
        _fill(document, JIRA_LINKED_ISSUE, package.jira_ticket_key)
        _fill(
            document,
            DATE_OPENED,
            organization_date(package.created_at) if package.created_at else None,
        )
        _fill(document, AUTHOR, package.author_identity)
        _fill(document, CHECKLIST_USED, checklist_name)
        _fill(
            document,
            SUPPORTING_INPUTS,
            "\n".join([*diff_names, preselected_build_text(package)]),
        )
        _fill(document, SVN_LINK, folder_link)
        out = BytesIO()
        document.save(out)
        return out.getvalue()
