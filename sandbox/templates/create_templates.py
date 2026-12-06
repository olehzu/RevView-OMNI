"""Write synthetic look-alike export templates outside the repository (design/cls.md).

The client's Review Checklist and Review Record templates are confidential and never
enter the repository (``CO-public-repository``). These look-alikes have the client's
structure (tabs, two-row merged headers, the Compliance Check group, the Y/N/N/A
dropdown, formatting, and the record's sections) so the sandbox shows what the export
really produces. Every piece of text is the team's own wording, and every name is a
stand-in (Synthetic Co, PRD100, shared/alpha/beta). Synthetic Data only
(``CO-sandbox-development``).

Usage, with the backend's environment active (it has openpyxl and python-docx):
    python sandbox/templates/create_templates.py              # ~/revview-sandbox/templates
    python sandbox/templates/create_templates.py --out D:/revview/templates

It prints the two settings to give the Application.
"""

import argparse
from pathlib import Path

from docx import Document
from docx.document import Document as DocxDocument
from docx.shared import Pt
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

DEFAULT_OUT = Path.home() / "revview-sandbox" / "templates"
CHECKLIST = "synthetic-review-checklist.xlsx"
RECORD = "synthetic-review-record.docx"

COMPANY = "Synthetic Co, Inc."
PRODUCT = "PRD100"

PLATFORM_TABS = ("Shared", "Alpha", "Beta")
"""One Review Data tab per Platform, titled ``Review Data - <Platform>``."""

FIRST_DATA_ROW = 7
LAST_ANSWER_ROW = 500

DATA_COLUMNS = (
    ("A", "Filename"),
    ("B", "Reason for change"),
    ("C", "Link (SVN URL) (Initial)"),
    ("D", "SVN Revision"),
    ("E", "Last Author"),
    ("F", "Reviewer"),
    ("G", "Review Date"),
    ("R", "Reviewer Comments"),
    ("S", "Author Response"),
    ("T", "Moderator Decision"),
    ("U", "Escalation Outcome"),
    ("V", "SVN Revision (Final)"),
    ("W", "Link (SVN URL) (Final)"),
)
"""Headers merged over rows 5 and 6; the checks fill H to Q."""

CHECKS = (
    ("Traces to ticket", "Every change in the file traces to the linked ticket."),
    (
        "Does what is asked",
        "The change does what the ticket and its requirement ask, and nothing more.",
    ),
    ("Static analysis", "Static analysis shows no new warnings, or each one is justified."),
    ("Coding standard", "The file follows the team's coding standard."),
    ("Readable", "Names, structure, and layout make the intent clear."),
    ("Error handling", "Every failure path is handled and reported."),
    ("Resource use", "Memory, stack, and timing stay within their budgets."),
    ("Testable", "The code can be tested without changing it."),
    ("Tests updated", "Unit tests cover the change and pass."),
    ("Comments accurate", "Comments and interface notes match the code."),
)
"""The ten compliance checks, columns H to Q, under the "Compliance Check" group."""

CHECK_COLUMNS = "HIJKLMNOPQ"
ANSWERS = '"Y,N,N/A"'

OVERVIEW_FIELDS = (
    ("SVN Repository", "The SVN Branch the reviewed files come from."),
    ("Jenkins test build", "The Jenkins Build that tested the change."),
    ("Filename", "The file under review, with its extension."),
    ("Reason for change", "Why the file changed, in a sentence."),
    ("Link (SVN URL) (Initial)", "Where the file under review lives in SVN."),
    ("SVN Revision", "The Revision under review."),
    ("Last Author", "Who committed the file's latest Revision."),
    ("Reviewer, Review Date", "Who reviewed the file, and when."),
    ("Compliance checks", "Y, N, or N/A for each check below."),
    ("Comments and responses", "Findings, the Author's answer, the decision."),
    ("Final Revision and link", "Where the corrected file lives after fixes."),
)

# The record's tables. The writer looks up seven labels (design/cls.md, Field
# mapping), each of which appears exactly once as the first cell of a row:
# "Item under review", "Jira Linked PR/CR Issue", "Date opened", "Author" (the
# Participants row; its value goes in Name), "Checklist Used", "Supporting inputs",
# and "SVN Link to Completed Review Package".
RECORD_SUMMARY_ROWS = (
    "Item under review",
    "Review type",
    "Review method",
    "Jira Linked PR/CR Issue",
)
RECORD_SUMMARY_PRESETS = {
    "Review type": "☐ Group review    ☐ Individual review",
    "Review method": "☐ Meeting    ☐ Offline (comments only)",
}
RECORD_DATE_ROWS = ("Date opened", "Responses due", "Review held", "Date closed")
RECORD_PARTICIPANT_HEADINGS = ("Role", "Name", "Checklist returned?", "Attended?")
RECORD_PARTICIPANT_ROLES = ("Reviewer 1", "Reviewer 2", "Moderator", "Author")
RECORD_MATERIAL_ROWS = (
    "Checklist Used",
    "Supporting inputs",
    "Expected outputs",
    "SVN Link to Completed Review Package",
)
RECORD_FINDING_HEADINGS = ("#", "Finding", "Decision", "Action owner", "Due")
RECORD_FINDING_DECISIONS = "☐ Accept as is\n☐ Fix now\n☐ Fix later\n☐ New ticket"
RECORD_NOTES = (
    "Record anything else here: findings in detail, reasons for decisions, and "
    "anything that needs escalating."
)

_BOLD = Font(bold=True)
_HEADER_FILL = PatternFill("solid", fgColor="DDE7F3")


def checklist() -> Workbook:
    """The look-alike Review Checklist: an overview tab and one data tab per Platform."""
    book = Workbook()
    overview = book.active
    assert overview is not None
    overview.title = "Fields and Checks"
    overview["A1"] = "Code Review Checklist and Data Form"
    overview["A1"].font = Font(bold=True, size=14)
    overview["A2"] = f"{COMPANY}, {PRODUCT} (synthetic look-alike template)"
    overview["A4"] = "Field"
    overview["B4"] = "What goes in it"
    for row, (name, help_text) in enumerate(OVERVIEW_FIELDS, start=5):
        overview[f"A{row}"] = name
        overview[f"B{row}"] = help_text
    start = 5 + len(OVERVIEW_FIELDS) + 1
    overview[f"A{start}"] = "Check"
    overview[f"B{start}"] = "Meaning"
    for row, (name, meaning) in enumerate(CHECKS, start=start + 1):
        overview[f"A{row}"] = name
        overview[f"B{row}"] = meaning
    for cell in ("A4", "B4", f"A{start}", f"B{start}"):
        overview[cell].font = _BOLD
        overview[cell].fill = _HEADER_FILL
    overview.column_dimensions["A"].width = 28
    overview.column_dimensions["B"].width = 70

    for platform in PLATFORM_TABS:
        _data_tab(book, platform)
    return book


def _data_tab(book: Workbook, platform: str) -> None:
    """Lay out the synthetic Review Checklist data worksheet for one Platform."""
    sheet = book.create_sheet(f"Review Data - {platform}")
    sheet["A1"] = "SVN Repository:"
    sheet["A2"] = "Requirements baseline:"
    sheet["A3"] = "Jenkins test build:"
    for cell in ("A1", "A2", "A3"):
        sheet[cell].font = _BOLD
    for column, title in DATA_COLUMNS:
        sheet[f"{column}5"] = title
        sheet.merge_cells(f"{column}5:{column}6")
    sheet["H5"] = "Compliance Check"
    sheet.merge_cells("H5:Q5")
    for column, (name, _) in zip(CHECK_COLUMNS, CHECKS, strict=True):
        sheet[f"{column}6"] = name
    for row in sheet["A5:W6"]:
        for cell in row:
            cell.font = _BOLD
            cell.fill = _HEADER_FILL
            cell.alignment = Alignment(wrap_text=True, vertical="center")
    answers = DataValidation(type="list", formula1=ANSWERS, allow_blank=True)
    answers.add(f"H{FIRST_DATA_ROW}:Q{LAST_ANSWER_ROW}")
    sheet.add_data_validation(answers)
    widths = {"A": 28, "B": 28, "C": 48, "D": 12, "E": 16, "F": 16, "G": 14}
    widths |= {c: 12 for c in CHECK_COLUMNS}
    widths |= {"R": 36, "S": 36, "T": 24, "U": 24, "V": 14, "W": 40}
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width
    sheet.freeze_panes = f"B{FIRST_DATA_ROW}"


def record() -> DocxDocument:
    """The look-alike Review Record: a title, then its sections and tables."""
    document = Document()
    style = document.styles["Normal"]
    style.font.size = Pt(10)  # type: ignore[attr-defined]
    document.add_heading("Review Record", level=0)
    document.add_paragraph(f"{COMPANY}, {PRODUCT} (synthetic look-alike template)")

    document.add_heading("Review summary", level=1)
    _label_table(document, RECORD_SUMMARY_ROWS, RECORD_SUMMARY_PRESETS)
    document.add_heading("Dates", level=1)
    _label_table(document, RECORD_DATE_ROWS, {})
    document.add_heading("Participants", level=1)
    people = document.add_table(rows=1, cols=len(RECORD_PARTICIPANT_HEADINGS))
    people.style = "Table Grid"
    for cell, title in zip(
        people.rows[0].cells, RECORD_PARTICIPANT_HEADINGS, strict=True
    ):
        cell.text = title
    for role in RECORD_PARTICIPANT_ROLES:
        people.add_row().cells[0].text = role
    document.add_heading("Review materials", level=1)
    _label_table(document, RECORD_MATERIAL_ROWS, {})

    document.add_heading("Findings", level=1)
    findings = document.add_table(rows=1, cols=len(RECORD_FINDING_HEADINGS))
    findings.style = "Table Grid"
    for cell, title in zip(findings.rows[0].cells, RECORD_FINDING_HEADINGS, strict=True):
        cell.text = title
    for number in range(1, 6):
        cells = findings.add_row().cells
        cells[0].text = f"{number}."
        cells[2].text = RECORD_FINDING_DECISIONS
    document.add_heading("Notes", level=1)
    document.add_paragraph(RECORD_NOTES)
    return document


def _label_table(
    document: DocxDocument, labels: tuple[str, ...], preset: dict[str, str]
) -> None:
    """Add a Review Record table with one row per template label."""
    table = document.add_table(rows=0, cols=2)
    table.style = "Table Grid"
    for label in labels:
        cells = table.add_row().cells
        cells[0].text = label
        cells[1].text = preset.get(label, "")


def main() -> None:
    """Write the synthetic Review Checklist and Review Record templates to disk."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    out: Path = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    checklist_path, record_path = out / CHECKLIST, out / RECORD
    checklist().save(checklist_path)
    record().save(str(record_path))
    print(f"REVVIEW_CHECKLIST_TEMPLATE={checklist_path}")
    print(f"REVVIEW_RECORD_TEMPLATE={record_path}")


if __name__ == "__main__":
    main()
