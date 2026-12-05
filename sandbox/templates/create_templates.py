"""Write synthetic look-alike export templates outside the repository (design/cls.md).

The client's Review Checklist and Review Record templates are confidential and never
enter the repository (``CO-public-repository``). These stand-ins hold only the labels
and headings the export's Field mapping names, and no other text, so no wording from
the client's templates can drift in. Synthetic Data only (``CO-sandbox-development``).

Usage, with the backend's environment active (it has openpyxl and python-docx):
    python sandbox/templates/create_templates.py              # ~/revview-sandbox/templates
    python sandbox/templates/create_templates.py --out D:/revview/templates

It prints the two settings to give the Application.
"""

import argparse
from pathlib import Path

from docx import Document
from openpyxl import Workbook

DEFAULT_OUT = Path.home() / "revview-sandbox" / "templates"
CHECKLIST = "synthetic-review-checklist.xlsx"
RECORD = "synthetic-review-record.docx"

PLATFORMS = ("shared", "alpha", "beta")

# Row 5 of each Platform tab. The check columns are numbered, not worded.
HEADINGS = [
    "Filename",
    "Reason for file change",
    "SVN link",
    "Revision",
    "Last author",
    "Reviewer",
    "Review date",
    *(f"Check {n}" for n in range(1, 11)),
    "Reviewer comments",
    "Author response",
    "Disposition",
    "Final revision",
    "Final SVN link",
]

RECORD_FIELDS = [
    "Jira Linked PR/CR Issue",
    "Checklist Used",
    "SVN Link to Completed Review Package",
]


def write_checklist(path: Path) -> None:
    workbook = Workbook()
    first = workbook.active
    assert first is not None
    workbook.remove(first)
    for platform in PLATFORMS:
        sheet = workbook.create_sheet(f"Review Data - {platform}")
        sheet["A1"] = "SVN Repository:"
        sheet["A3"] = "Jenkins test build:"
        for column, heading in enumerate(HEADINGS, start=1):
            sheet.cell(row=5, column=column, value=heading)
    workbook.save(path)


def write_record(path: Path) -> None:
    document = Document()
    document.add_heading("Review Record", level=1)
    table = document.add_table(rows=len(RECORD_FIELDS), cols=2)
    for row, label in zip(table.rows, RECORD_FIELDS, strict=True):
        row.cells[0].text = label
    document.save(str(path))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    out: Path = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    checklist, record = out / CHECKLIST, out / RECORD
    write_checklist(checklist)
    write_record(record)
    print(f"REVVIEW_CHECKLIST_TEMPLATE={checklist}")
    print(f"REVVIEW_RECORD_TEMPLATE={record}")


if __name__ == "__main__":
    main()
