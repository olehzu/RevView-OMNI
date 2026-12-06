"""The export's settings, read once at startup (section 8.2.6, design/cls.md).

    REVVIEW_CHECKLIST_TEMPLATE  path to the Review Checklist template (.xlsx)
    REVVIEW_RECORD_TEMPLATE     path to the Review Record template (.docx)
    REVVIEW_EXPORT_PREFIX       the Review Record file name's prefix

The template paths are optional at startup: only export needs them, so a missing one
is reported as extension 2b at export time and review preparation keeps running.
"""

import os
from dataclasses import dataclass

DEFAULT_PREFIX = "SYNCO-PRD100"  # the stand-in prefix, until the client's is set


@dataclass(frozen=True)
class ExportSettings:
    """Configure the two optional template paths and Review Record filename prefix."""

    checklist_template: str | None = None
    record_template: str | None = None
    prefix: str = DEFAULT_PREFIX

    @classmethod
    def from_environment(cls) -> "ExportSettings":
        """Read template paths and resolve the default filename prefix."""

        def setting(name: str) -> str | None:
            """Normalize absent, blank, and whitespace-only environment settings to
            None.
            """
            return (os.environ.get(name) or "").strip() or None

        return cls(
            checklist_template=setting("REVVIEW_CHECKLIST_TEMPLATE"),
            record_template=setting("REVVIEW_RECORD_TEMPLATE"),
            prefix=setting("REVVIEW_EXPORT_PREFIX") or DEFAULT_PREFIX,
        )
