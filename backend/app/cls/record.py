"""Fills the Review Record (design/cls.md, Field mapping, Review Record).

Only the fields below are written; every other field, table, and checkbox stays as
the template has it (OI-41, OI-46). A field is the table row whose first cell reads
its label, trimmed and ignoring case; a label found zero times or more than once is
2b. A field the package holds no value for is left as the template has it, never
filled with a substitute.
"""

from collections.abc import Sequence
from copy import deepcopy
from datetime import datetime
from io import BytesIO
from zoneinfo import ZoneInfo

from docx.document import Document
from docx.oxml import OxmlElement
from docx.table import Table, _Row
from docx.text.paragraph import Paragraph

from app.ass.models import ReviewComment
from app.cls.checklist import preselected_build_text
from app.cls.closure_models import ClosureContent
from app.cls.errors import RECORD_TEMPLATE, ExportTemplateUnavailable
from app.rev.models import ReviewPackage

ITEM_UNDER_REVIEW = "Item under review"
JIRA_LINKED_ISSUE = "Jira Linked PR/CR Issue"
DATE_OPENED = "Date opened"
AUTHOR = "Author"
CHECKLIST_USED = "Checklist Used"
SUPPORTING_INPUTS = "Supporting inputs"
SVN_LINK = "SVN Link to Completed Review Package"
# Closure's places (design/cls.md, Closure fields; provisional, OI-72).
DATE_CLOSED = "Date closed"
REVIEWER_ROW = "Reviewer {n}"
NOTES = "Notes"
FINDING_NUMBER = "#"
FINDING = "Finding"

ORGANIZATION_TIME_ZONE = ZoneInfo("America/Chicago")
"""Dates are shown in the organization's time zone, Central Time (section 8.2.2)."""


def organization_date(moment: datetime) -> str:
    """The calendar date of a UTC instant in Central Time, as ``YYYY-MM-DD``."""
    return moment.astimezone(ORGANIZATION_TIME_ZONE).date().isoformat()


def _rows_labelled(document: Document, label: str) -> list[_Row]:
    """Every table row whose first cell reads ``label``, trimmed, ignoring case."""
    wanted = label.casefold()
    return [
        row
        for table in document.tables
        for row in table.rows
        if row.cells and row.cells[0].text.strip().casefold() == wanted
    ]


def _field_row(document: Document, label: str) -> _Row:
    """Locate the unique template row whose first cell matches the field label."""
    rows = _rows_labelled(document, label)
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
        closure: ClosureContent | None = None,
    ) -> bytes:
        """Fill the supplied document in place and return its DOCX bytes. With a
        closure, also fill Date closed, the Reviewers, the outcome in Notes, and the
        findings table; without one, the output is export's."""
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
        if closure is not None:
            _fill_closure(document, closure)
        out = BytesIO()
        document.save(out)
        return out.getvalue()


def _fill_closure(document: Document, closure: ClosureContent) -> None:
    """Closure's fields (design/cls.md, Closure fields, Review Record). Each place is
    found by its label, and a missing or repeated one is 2b, as for export."""
    closed_on = organization_date(closure.closed_at_utc)
    _fill(document, DATE_CLOSED, closed_on)
    _fill_reviewers(
        document, sorted({a.reviewer_identity for a in closure.assessments})
    )
    _insert_outcome(document, closure, closed_on)
    _fill_findings(_findings_table(document), closure.findings)


def _fill_reviewers(document: Document, reviewers: list[str]) -> None:
    """``Reviewer 1``, ``Reviewer 2``, … in row order, one name each, sorted; the
    last row lists the rest after ``, ``. ``Reviewer 1`` must be there."""
    rows: list[_Row] = []
    while True:
        label = REVIEWER_ROW.format(n=len(rows) + 1)
        found = _rows_labelled(document, label)
        if len(found) > 1 or (not found and not rows):
            count = "no" if not found else "more than one"
            raise ExportTemplateUnavailable(
                RECORD_TEMPLATE, f'has {count} "{label}" field'
            )
        if not found:
            break
        rows.append(found[0])
    for index, row in enumerate(rows):
        last = index == len(rows) - 1
        names = reviewers[index:] if last else reviewers[index : index + 1]
        if names:
            _fill(document, row.cells[0].text.strip(), ", ".join(names))


def _insert_outcome(document: Document, closure: ClosureContent, on: str) -> None:
    """A paragraph directly after the one ``Notes`` heading, before the template's
    own Notes text, which stays."""
    headings = [
        p
        for p in document.paragraphs
        if p.style is not None
        and (p.style.name or "").startswith("Heading")
        and p.text.strip().casefold() == NOTES.casefold()
    ]
    if len(headings) != 1:
        count = "no" if not headings else "more than one"
        raise ExportTemplateUnavailable(
            RECORD_TEMPLATE, f'has {count} "{NOTES}" heading'
        )
    element = OxmlElement("w:p")
    headings[0]._p.addnext(element)
    record = closure.record
    run = Paragraph(element, headings[0]._parent).add_run(
        f"Final review outcome: {record.final_status.value}. "
        f"Closed by {record.closed_by} on {on}."
    )
    if record.disposition:
        run.add_break()
        run.add_text(f"Disposition: {record.disposition}")


def _findings_table(document: Document) -> tuple[Table, int, int]:
    """The one table whose header row has ``#`` and ``Finding`` cells, with those
    two columns."""
    found = []
    for table in document.tables:
        if not table.rows:
            continue
        header = [c.text.strip().casefold() for c in table.rows[0].cells]
        if FINDING_NUMBER.casefold() in header and FINDING.casefold() in header:
            found.append(
                (
                    table,
                    header.index(FINDING_NUMBER.casefold()),
                    header.index(FINDING.casefold()),
                )
            )
    if len(found) != 1:
        count = "no" if not found else "more than one"
        raise ExportTemplateUnavailable(RECORD_TEMPLATE, f"has {count} findings table")
    return found[0]


def _finding_text(finding: ReviewComment) -> str:
    """The description, then the status and the Author's position (3a1)."""
    position = (
        finding.author_position.value if finding.author_position else "no response"
    )
    return (
        f"{finding.description}\n"
        f"Status: {finding.resolution_status.value}. Author: {position}."
    )


def _fill_findings(
    found: tuple[Table, int, int], findings: list[ReviewComment]
) -> None:
    """One row per finding in id order. The template's rows below the header are used
    first; further rows copy the last row, so its formatting and the Decision,
    Action owner, and Due content stay as the template has them. Rows left over
    stay as they are."""
    table, number_column, finding_column = found
    for index, finding in enumerate(findings):
        if index + 1 < len(table.rows):
            row = table.rows[index + 1]
        else:
            copied = deepcopy(table.rows[-1]._tr)
            table._tbl.append(copied)
            row = table.rows[-1]
        row.cells[number_column].text = finding.finding_id
        row.cells[finding_column].text = _finding_text(finding)
