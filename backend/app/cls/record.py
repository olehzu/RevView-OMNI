"""Fills the Review Record (design/cls.md, Field mapping, Review Record).

Only three fields are written; every other field, table, and checkbox stays as the
template has it (OI-41, OI-46). A field is the table row whose first cell reads its
label, trimmed and ignoring case; a label found zero times or more than once is 2b.
"""

from io import BytesIO

from docx.document import Document
from docx.table import _Row

from app.cls.errors import RECORD_TEMPLATE, ExportTemplateUnavailable
from app.rev.models import ReviewPackage

JIRA_LINKED_ISSUE = "Jira Linked PR/CR Issue"
CHECKLIST_USED = "Checklist Used"
SVN_LINK = "SVN Link to Completed Review Package"


def _field_row(document: Document, label: str) -> _Row:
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


def _fill(document: Document, label: str, value: str) -> None:
    """Writes ``value`` in the first cell right of the label that is not part of the
    label cell when cells are merged."""
    cells = _field_row(document, label).cells
    label_cell = cells[0]._tc
    target = next((c for c in cells if c._tc is not label_cell), None)
    if target is None:
        raise ExportTemplateUnavailable(
            RECORD_TEMPLATE, f'has no cell for the "{label}" value'
        )
    target.text = value


class RecordWriter:
    def write(
        self,
        package: ReviewPackage,
        document: Document,
        checklist_name: str,
        folder_link: str,
    ) -> bytes:
        _fill(document, JIRA_LINKED_ISSUE, package.jira_ticket_key)
        _fill(document, CHECKLIST_USED, checklist_name)
        _fill(document, SVN_LINK, folder_link)
        out = BytesIO()
        document.save(out)
        return out.getvalue()
