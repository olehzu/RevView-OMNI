"""Opens the two export templates from their configured paths (design/cls.md, 2b).

Each export opens fresh copies, so one export's filling never reaches the next.
"""

from pathlib import Path

import docx
from docx.document import Document
from openpyxl import Workbook, load_workbook

from app.cls.errors import (
    CHECKLIST_TEMPLATE,
    RECORD_TEMPLATE,
    ExportTemplateUnavailable,
)
from app.cls.settings import ExportSettings


def _existing(path: str | None, template: str) -> Path:
    """Resolve the configured template to an existing file or report it as unavailable."""
    if path is None:
        raise ExportTemplateUnavailable(template, "is not configured")
    found = Path(path)
    if not found.is_file():
        raise ExportTemplateUnavailable(template, "is missing")
    return found


class TemplateStore:
    """Open fresh templates so callers can modify a document independently."""

    def __init__(self, settings: ExportSettings) -> None:
        """Keep the configuration used to locate the two templates."""
        self._settings = settings

    def checklist(self) -> Workbook:
        """Load the configured Excel workbook or raise a checklist template error."""
        path = _existing(self._settings.checklist_template, CHECKLIST_TEMPLATE)
        try:
            return load_workbook(path)
        except Exception:  # noqa: BLE001 - any file openpyxl cannot read is 2b, not 3b
            raise ExportTemplateUnavailable(
                CHECKLIST_TEMPLATE, "cannot be opened as an Excel workbook"
            ) from None

    def record(self) -> Document:
        """Load the configured Word document or raise a record template error."""
        path = _existing(self._settings.record_template, RECORD_TEMPLATE)
        try:
            return docx.Document(str(path))
        except Exception:  # noqa: BLE001 - any file python-docx cannot read is 2b
            raise ExportTemplateUnavailable(
                RECORD_TEMPLATE, "cannot be opened as a Word document"
            ) from None
