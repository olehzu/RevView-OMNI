"""UC-CLS-export-review-artifacts through the API and its writers (design/cls.md, Tests).

Each test gets a fresh store holding a "Materials assembled" package, assembled from
Synthetic Data, a fresh SVN fake, and fresh copies of the sandbox's synthetic
templates (section 8.2.10).
"""

import logging
import shutil
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Any
from urllib.parse import quote

import docx
import pytest
from docx.document import Document as DocxDocument
from docx.shared import Inches
from docx.table import Table, _Row
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook

from app.cls import export as export_module
from app.cls.router import get_export_settings
from app.cls.settings import ExportSettings
from app.integration.jenkins import FakeJenkinsAdapter
from app.integration.svn import FakeCommit, FakeSvnAdapter
from app.main import app
from app.rev import fixtures
from app.rev.assembly import AssemblyService
from app.rev.models import (
    JiraTicketContext,
    MissingMaterial,
    Platform,
    ReviewPackage,
    ReviewPackageStatus,
)
from app.rev.repository import ReviewPackageRepository
from app.rev.router import get_repository, get_svn_adapter

REVIEW_ID = fixtures.REVIEW_ID
TICKET = fixtures.JIRA_TICKET_KEY  # "SYN-1"
EXPORT = f"/api/v1/review-packages/{REVIEW_ID}/export"
LINK_BASE = "https://svn.example.invalid/repo"
CREATE_TEMPLATES = (
    Path(__file__).resolve().parents[2]
    / "sandbox"
    / "templates"
    / "create_templates.py"
)
CHECKLIST_FILE = f"{TICKET} Review Checklist.xlsx"
RECORD_FILE = f"SYNCO-PRD100-RR-{TICKET}.docx"


@pytest.fixture(scope="session")
def template_source(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The sandbox script's synthetic templates, written once."""
    out = tmp_path_factory.mktemp("templates")
    subprocess.run(
        [sys.executable, str(CREATE_TEMPLATES), "--out", str(out)],
        check=True,
        capture_output=True,
    )
    return out


def _assembled() -> ReviewPackage:
    """The fixture package after a real assembly: "Materials assembled", build #57."""
    repository = ReviewPackageRepository()
    repository.save(fixtures.review_package())
    package = AssemblyService(
        repository,
        FakeSvnAdapter(branches=fixtures.svn_branches()),
        FakeJenkinsAdapter(builds=fixtures.jenkins_builds()),
    ).assemble(REVIEW_ID)
    assert package.status == ReviewPackageStatus.MATERIALS_ASSEMBLED
    return package


@dataclass
class World:
    """Bundle export fixtures, the SVN fake, and an isolated API client."""

    client: TestClient
    repository: ReviewPackageRepository
    svn: FakeSvnAdapter
    checklist: Path
    record: Path
    settings: ExportSettings

    def export(self) -> Any:
        """Request artifact export through the API."""
        return self.client.post(EXPORT)

    def store(self, **changes: Any) -> ReviewPackage:
        """Seed the package used by the export scenario."""
        package = self.package().model_copy(update=changes)
        self.repository.save(package)
        return package

    def package(self) -> ReviewPackage:
        """Read the current package snapshot from the fixture repository."""
        package = self.repository.get(REVIEW_ID)
        assert package is not None
        return package

    def commit(self) -> FakeCommit:
        """Return the synthetic SVN commit produced by the export."""
        assert len(self.svn.commits) == 1
        return self.svn.commits[0]


@pytest.fixture
def world(template_source: Path, tmp_path: Path) -> Iterator[World]:
    """Wire isolated export settings, repository state, and SVN into the API."""
    checklist = Path(
        shutil.copy(template_source / "synthetic-review-checklist.xlsx", tmp_path)
    )
    record = Path(
        shutil.copy(template_source / "synthetic-review-record.docx", tmp_path)
    )
    repository = ReviewPackageRepository()
    repository.save(_assembled())
    svn = FakeSvnAdapter(branches={}, link_base=LINK_BASE)
    w = World(
        TestClient(app, raise_server_exceptions=False),
        repository,
        svn,
        checklist,
        record,
        ExportSettings(str(checklist), str(record)),
    )
    app.dependency_overrides[get_repository] = lambda: repository
    app.dependency_overrides[get_svn_adapter] = lambda: svn
    app.dependency_overrides[get_export_settings] = lambda: w.settings
    yield w
    app.dependency_overrides.clear()


def _sheet_rows(workbook: Workbook, platform: str) -> list[list[Any]]:
    """Read worksheet values for the requested Platform."""
    sheet = workbook[f"Review Data - {platform.capitalize()}"]
    return [list(r) for r in sheet.iter_rows(min_row=7, values_only=True)]


JIRA_FIELD = "Jira Linked PR/CR Issue"
CHECKLIST_FIELD = "Checklist Used"
SVN_FIELD = "SVN Link to Completed Review Package"
ITEM_FIELD = "Item under review"
DATE_FIELD = "Date opened"
AUTHOR_FIELD = "Author"  # the Participants row; its value is the Name column
INPUTS_FIELD = "Supporting inputs"
FILLED = (
    JIRA_FIELD,
    CHECKLIST_FIELD,
    SVN_FIELD,
    ITEM_FIELD,
    DATE_FIELD,
    AUTHOR_FIELD,
    INPUTS_FIELD,
)


def _record(source: bytes | Path) -> DocxDocument:
    """Open a Review Record from committed bytes or a local template path."""
    return docx.Document(BytesIO(source) if isinstance(source, bytes) else str(source))


def _field_row(document: DocxDocument, label: str) -> tuple[Table, _Row]:
    """The one table row whose first cell reads ``label``."""
    found = [
        (table, row)
        for table in document.tables
        for row in table.rows
        if row.cells[0].text.strip() == label  # a merge joins paragraphs with "\n"
    ]
    assert len(found) == 1, label
    return found[0]


def _field_value(content: bytes, label: str) -> str:
    """Read a labeled field from the generated Review Record."""
    return _field_row(_record(content), label)[1].cells[1].text


def _table_texts(document: DocxDocument) -> list[list[list[str]]]:
    """Capture table cell text to compare the template and generated document."""
    return [
        [[cell.text for cell in row.cells] for row in table.rows]
        for table in document.tables
    ]


def _committed_checklist(w: World) -> Workbook:
    """Open the Review Checklist from the synthetic SVN commit."""
    return load_workbook(BytesIO(w.commit().files[CHECKLIST_FILE]))


# Main success scenario, steps 1 to 5.


def test_main_flow_commits_everything_in_one_commit_and_reports_it(world: World):
    """Verify that SVN receives all artifacts in one commit and the API reports it."""
    response = world.export()

    assert response.status_code == 200
    data = response.json()["data"]
    commit = world.commit()
    assert data == {
        "folder": f"reviews/{TICKET}",
        "folder_link": f"{LINK_BASE}/reviews/{TICKET}",
        "revision": commit.revision,
        "files": [
            CHECKLIST_FILE,
            RECORD_FILE,
            f"{TICKET}-shared-tools.diff",
            f"{TICKET}-alpha-code.diff",
            f"{TICKET}-alpha-tests.diff",
        ],
    }
    assert commit.folder == f"reviews/{TICKET}"
    assert list(commit.files) == data["files"]
    assert commit.message == f"Export review {REVIEW_ID} for {TICKET}"
    stored = {
        (d.platform.value, d.category.value): d.diff for d in world.package().diffs
    }
    for (platform, category), text in stored.items():
        assert commit.files[f"{TICKET}-{platform}-{category}.diff"] == text.encode()


def test_export_leaves_the_review_package_unchanged(world: World):
    """POST-2: the review state and its recorded assessments are preserved."""
    before = world.package()

    world.export()

    assert world.package() == before


# Step 3, checklist content.


def test_checklist_lists_each_platforms_changed_files_from_row_7(world: World):
    """Verify that the checklist lists each Platform's changed files from row 7."""
    world.export()
    workbook = _committed_checklist(world)

    alpha = _sheet_rows(workbook, "alpha")
    branch = "code/alpha/branches/SYN-1-timer-fix"
    assert [row[:5] for row in alpha] == [
        [
            "scheduler.c",
            None,
            f"https://svn.example.invalid/repo/{branch}/src/scheduler.c?p=1042",
            "1042",
            "j.rivera",
        ],
        [
            "scheduler.h",
            None,
            f"https://svn.example.invalid/repo/{branch}/src/scheduler.h?p=1042",
            "1042",
            "j.rivera",
        ],
        [
            "test_scheduler.c",
            None,
            f"{LINK_BASE}/tests/alpha/branches/SYN-1-timer-fix/test_scheduler.c?p=1042",
            "1042",
            "j.rivera",
        ],
    ]
    # Column B (the Author's reason) and F onward (the Reviewer's) stay blank.
    assert all(row[1] is None and all(v is None for v in row[5:]) for row in alpha)


def test_checklist_fills_b1_with_each_touched_branch_root_and_b3_with_the_build(
    world: World,
):
    """Verify that the checklist fills B1 with each touched branch root and B3 with the
    build.
    """
    world.export()
    alpha = _committed_checklist(world)["Review Data - Alpha"]

    assert alpha["B1"].value == (
        f"{LINK_BASE}/code/alpha/branches/SYN-1-timer-fix\n"
        f"{LINK_BASE}/tests/alpha/branches/SYN-1-timer-fix"
    )
    assert alpha["B3"].value == "#57 SYN-1 timer fix (SUCCESS)"


def test_an_untouched_platforms_tab_is_kept_with_no_rows_and_blank_b1_b3(
    world: World,
):
    """Keep untouched Platform tabs with blank branch, build, and file fields."""
    world.export()
    workbook = _committed_checklist(world)

    beta = workbook["Review Data - Beta"]
    assert beta["B1"].value is None and beta["B3"].value is None
    assert beta["A5"].value == "Filename"
    assert all(all(v is None for v in row) for row in _sheet_rows(workbook, "beta"))


def test_each_tabs_files_equal_that_platforms_diff_files(world: World):
    """BR-diff-checklist-match."""
    world.export()
    workbook = _committed_checklist(world)

    for platform in Platform:
        listed = [row[2] for row in _sheet_rows(workbook, platform.value) if row[0]]
        in_diffs = sorted(
            (
                f
                for d in world.package().diffs
                if d.platform == platform
                for f in d.changed_files
            ),
            key=lambda f: f.path,
        )
        assert listed == [f.repository_link for f in in_diffs]


def test_a_blank_last_author_stays_blank(world: World):
    """Verify that a blank last author stays blank."""
    package = world.package()
    package.diffs[0].changed_files[0].last_author = None
    world.repository.save(package)

    world.export()

    shared = _sheet_rows(_committed_checklist(world), "shared")
    assert shared[0][0] == "timer.py" and shared[0][4] is None


def _layout(sheet: Any) -> dict[str, Any]:
    """What the template fixes and the export must keep: merges, validations, header
    styles, column widths, and frozen panes."""
    return {
        "merged": sorted(str(r) for r in sheet.merged_cells.ranges),
        "validations": sorted(
            (str(v.sqref), v.type, v.formula1, v.allow_blank)
            for v in sheet.data_validations.dataValidation
        ),
        "header": [
            (c.coordinate, c.value, c.font.b, c.fill.fgColor.rgb, c.alignment.wrap_text)
            for row in sheet["A5:W6"]
            for c in row
        ],
        "labels": [(c.coordinate, c.value, c.font.b) for c in sheet["A"][:3]],
        "widths": {k: d.width for k, d in sheet.column_dimensions.items()},
        "freeze": sheet.freeze_panes,
    }


def test_the_checklist_keeps_the_templates_merges_validation_and_formatting(
    world: World,
):
    """Preserve the checklist template merges, validation rules, and formatting."""
    template = load_workbook(world.checklist)

    world.export()

    exported = _committed_checklist(world)
    assert exported.sheetnames == template.sheetnames
    for name in template.sheetnames:
        assert _layout(exported[name]) == _layout(template[name]), name
    # The overview tab is not touched at all.
    overview = "Fields and Checks"
    assert [[c.value for c in row] for row in exported[overview].iter_rows()] == [
        [c.value for c in row] for row in template[overview].iter_rows()
    ]
    # And the layout is the client's structure, not an empty one.
    alpha = exported["Review Data - Alpha"]
    assert "H5:Q5" in _layout(alpha)["merged"]
    assert ("H7:Q500", "list", '"Y,N,N/A"', True) in _layout(alpha)["validations"]
    assert alpha.freeze_panes == "B7"


# Step 3, record content.


def test_record_fills_the_three_fields_and_leaves_every_other_unchanged(
    world: World,
):
    """Check the export fields and preserve the remaining Review Record cells."""
    template = _record(world.record)

    world.export()

    content = world.commit().files[RECORD_FILE]
    assert _field_value(content, JIRA_FIELD) == TICKET
    assert _field_value(content, CHECKLIST_FIELD) == CHECKLIST_FILE
    assert _field_value(content, SVN_FIELD) == f"{LINK_BASE}/reviews/{TICKET}"
    filled = _record(content)
    # Every other cell, every paragraph, and every style is as the template has it.
    expected = _table_texts(template)
    for t, table in enumerate(expected):
        for row in table:
            if row[0] in FILLED:
                row[1] = _field_value(content, row[0])
        expected[t] = table
    assert _table_texts(filled) == expected
    assert [(p.text, p.style.name if p.style else None) for p in filled.paragraphs] == [
        (p.text, p.style.name if p.style else None) for p in template.paragraphs
    ]
    assert [t.style.name if t.style else None for t in filled.tables] == [
        t.style.name if t.style else None for t in template.tables
    ]


def _with_creation_context(world: World, created_at: datetime) -> None:
    """Seed the review creation fields that populate the Review Record."""
    world.store(
        created_at=created_at,
        author_identity="Synthetic Author",
        jira_ticket=JiraTicketContext(
            key=TICKET,
            title="Synthetic timer fix",
            status="In Progress",
            owner="Synthetic Owner A",
            assignee="Synthetic Assignee A",
            priority="High",
            platforms=[Platform.SHARED, Platform.ALPHA],
            updated_at=datetime(2026, 12, 1, 16, 20, tzinfo=UTC),
            description="Synthetic description.",
        ),
    )


def test_record_fills_the_four_fields_from_the_package(world: World):
    """Populate the Review Record fields captured during review creation."""
    _with_creation_context(world, datetime(2026, 12, 2, 20, 0, tzinfo=UTC))

    data = world.export().json()["data"]

    content = world.commit().files[RECORD_FILE]
    assert _field_value(content, ITEM_FIELD) == (
        f"{TICKET}: Synthetic timer fix (branch SYN-1-timer-fix)"
    )
    assert _field_value(content, DATE_FIELD) == "2026-12-02"
    assert _field_value(content, AUTHOR_FIELD) == "Synthetic Author"
    assert _field_value(content, INPUTS_FIELD).split("\n") == [
        *data["files"][2:],  # the committed Diff file names
        "#57 SYN-1 timer fix (SUCCESS)",
    ]


def test_date_opened_is_the_central_date_so_03_00_utc_is_the_day_before(
    world: World,
):
    """Section 8.2.2: 03:00 UTC on 3 December is 21:00 CST on 2 December."""
    _with_creation_context(world, datetime(2026, 12, 3, 3, 0, tzinfo=UTC))

    world.export()

    assert _field_value(world.commit().files[RECORD_FILE], DATE_FIELD) == "2026-12-02"


def test_a_seeded_package_leaves_what_it_does_not_hold_blank(world: World):
    """No creation time, Jira Ticket context, or author: blank, never a substitute
    such as the export date."""
    package = world.package()
    assert package.created_at is None and package.jira_ticket is None

    world.export()

    content = world.commit().files[RECORD_FILE]
    assert _field_value(content, DATE_FIELD) == ""
    assert _field_value(content, ITEM_FIELD) == ""
    assert _field_value(content, AUTHOR_FIELD) == ""
    assert _field_value(content, JIRA_FIELD) == TICKET


@pytest.mark.parametrize("label", [ITEM_FIELD, DATE_FIELD, AUTHOR_FIELD, INPUTS_FIELD])
def test_a_new_record_field_missing_from_the_template_is_unavailable(
    world: World, label: str
):
    """Looked up by label even when the package has no value for it."""
    document = _record(world.record)
    _field_row(document, label)[1].cells[0].text = "Something else"
    document.save(str(world.record))

    _unavailable(world.export(), "Review Record template")
    assert world.svn.commits == []


def test_record_value_skips_the_label_cell_when_it_is_merged(world: World):
    """Verify that record value skips the label cell when it is merged."""
    document = _record(world.record)
    table, _ = _field_row(document, JIRA_FIELD)
    table.add_column(Inches(1))
    for row in table.rows:
        row.cells[0].merge(row.cells[1])
    document.save(str(world.record))

    world.export()

    _, row = _field_row(_record(world.commit().files[RECORD_FILE]), JIRA_FIELD)
    assert row.cells[2].text == TICKET


# Step 3, file names.


def test_file_names_use_the_configured_prefix(world: World):
    """Verify that file names use the configured prefix."""
    world.settings = ExportSettings(
        str(world.checklist), str(world.record), prefix="SYN-PFX"
    )

    response = world.export()

    assert response.json()["data"]["files"][:2] == [
        CHECKLIST_FILE,
        f"SYN-PFX-RR-{TICKET}.docx",
    ]


# 2a, status.


@pytest.mark.parametrize(
    "status",
    [ReviewPackageStatus.IN_PREPARATION, ReviewPackageStatus.PENDING_BUILD_VALIDATION],
)
def test_a_package_not_materials_assembled_is_not_exportable(
    world: World, status: ReviewPackageStatus
):
    """Refuse artifact export unless the package is Materials assembled."""
    world.store(status=status)

    response = world.export()

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "REVIEW_PACKAGE_NOT_EXPORTABLE"
    assert status.value in error["message"]
    assert world.svn.commits == []


# 2b, templates.


def _unavailable(response: Any, template: str) -> None:
    """Assert the response identifies the unavailable template safely."""
    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "EXPORT_TEMPLATE_UNAVAILABLE"
    assert error["source"] is None
    assert template in error["message"]


TEMPLATES = [
    ("checklist", "Review Checklist template"),
    ("record", "Review Record template"),
]


@pytest.mark.parametrize(("which", "name"), TEMPLATES)
def test_a_template_with_no_path_is_unavailable(world: World, which: str, name: str):
    """Verify that a template with no path is unavailable."""
    world.settings = ExportSettings(
        None if which == "checklist" else str(world.checklist),
        None if which == "record" else str(world.record),
    )

    _unavailable(world.export(), name)
    assert world.svn.commits == []


@pytest.mark.parametrize(("which", "name"), TEMPLATES)
def test_a_missing_template_file_is_unavailable_and_its_path_is_not_shown(
    world: World, which: str, name: str
):
    """Verify that a missing template file is unavailable and its path is not shown."""
    path: Path = getattr(world, which)
    path.unlink()

    response = world.export()

    _unavailable(response, name)
    assert str(path) not in response.text and path.name not in response.text
    assert world.svn.commits == []


@pytest.mark.parametrize(("which", "name"), TEMPLATES)
def test_an_unreadable_template_is_unavailable(world: World, which: str, name: str):
    """Verify that an unreadable template is unavailable."""
    path: Path = getattr(world, which)
    path.write_bytes(b"not an office document")

    _unavailable(world.export(), name)
    assert world.svn.commits == []


def _edit_checklist(world: World, change: Any) -> None:
    """Apply a workbook mutation to the configured checklist fixture."""
    workbook = load_workbook(world.checklist)
    change(workbook)
    workbook.save(world.checklist)


@pytest.mark.parametrize(
    "change",
    [
        lambda wb: wb.remove(wb["Review Data - Beta"]),
        lambda wb: wb.copy_worksheet(wb["Review Data - Alpha"]).__setattr__(
            "title", "Copy - alpha"
        ),
    ],
    ids=["a Platform without a tab", "a Platform with two tabs"],
)
def test_a_checklist_without_exactly_one_tab_per_platform_is_unavailable(
    world: World, change: Any
):
    """Verify that a checklist without exactly one tab per platform is unavailable."""
    _edit_checklist(world, change)

    _unavailable(world.export(), "Review Checklist template")
    assert world.svn.commits == []


def test_tab_names_match_by_their_platform_suffix_ignoring_case(world: World):
    """Verify that tab names match by their platform suffix ignoring case."""
    _edit_checklist(
        world,
        lambda wb: setattr(wb["Review Data - Alpha"], "title", "Data Review - ALPHA"),
    )

    assert world.export().status_code == 200


# 3a, required data.


def test_a_package_without_diffs_is_incomplete(world: World):
    """Verify that a package without diffs is incomplete."""
    world.store(diffs=[])

    response = world.export()

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EXPORT_INCOMPLETE"
    assert "no Diffs" in response.json()["error"]["message"]
    assert world.svn.commits == []


def test_a_diff_without_changed_files_is_incomplete(world: World):
    """Verify that a diff without changed files is incomplete."""
    package = world.package()
    package.diffs[1].changed_files = []
    world.repository.save(package)

    response = world.export()

    assert response.status_code == 409
    assert "alpha code Diff has no Changed Files" in response.json()["error"]["message"]
    assert world.svn.commits == []


def test_a_changed_file_without_a_revision_is_incomplete(world: World):
    """Verify that a changed file without a revision is incomplete."""
    path = "code/alpha/branches/SYN-1-timer-fix/src/scheduler.c"
    world.store(missing=[MissingMaterial(path=path, missing="revision")])

    response = world.export()

    assert response.status_code == 409
    assert path in response.json()["error"]["message"]
    assert world.svn.commits == []


@pytest.mark.parametrize("key", ["", "SYN/1", "SYN-1@5", "..", "SYN 1", "SYN\\1"])
def test_a_ticket_key_that_cannot_name_one_folder_is_incomplete(world: World, key: str):
    """Verify that a ticket key that cannot name one folder is incomplete."""
    world.store(jira_ticket_key=key)

    response = world.export()

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EXPORT_INCOMPLETE"
    assert world.svn.commits == []


def test_blank_reviewer_fields_do_not_block_the_export(world: World):
    """3a4: nothing has been assessed yet, and the export still proceeds."""
    response = world.export()

    assert response.status_code == 200
    alpha = _sheet_rows(_committed_checklist(world), "alpha")
    assert all(all(v is None for v in row[5:]) for row in alpha)


# 3b, generation.


@pytest.mark.parametrize("writer", ["ChecklistWriter", "RecordWriter"])
def test_a_writer_that_fails_gives_generation_failed_and_commits_nothing(
    world: World, monkeypatch: pytest.MonkeyPatch, writer: str
):
    """Verify that a writer that fails gives generation failed and commits nothing."""

    def fail(*_: Any) -> bytes:
        """Simulate a document writer error before SVN can receive any files."""
        raise RuntimeError("synthetic generation failure")

    monkeypatch.setattr(getattr(export_module, writer), "write", fail)

    response = world.export()

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "EXPORT_GENERATION_FAILED"
    assert "synthetic generation failure" not in response.text
    assert world.svn.commits == []


# 4a, SVN.


def test_svn_not_answering_is_unavailable_never_success(world: World):
    """Report unavailable SVN evidence when export cannot confirm a commit."""
    world.svn.fail_on = {"commit_files"}

    response = world.export()

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SVN_UNAVAILABLE"
    assert response.json()["error"]["source"] == "SVN"
    assert "data" not in response.json()


def test_svn_refusing_the_commit_is_commit_failed(world: World):
    """Report a commit failure when SVN explicitly refuses the export."""
    world.svn.refuse_on = {"commit_files"}

    response = world.export()

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "SVN_COMMIT_FAILED"
    assert response.json()["error"]["source"] == "SVN"


# Label lookup (OI-41).


def test_checklist_labels_moved_to_other_rows_still_fill_the_right_cells(
    world: World,
):
    """Verify that the checklist labels moved to other rows still fill the right cells."""
    _edit_checklist(
        world,
        lambda wb: [
            wb[f"Review Data - {p.value.capitalize()}"].insert_rows(1, 2)
            for p in Platform
        ],
    )

    world.export()

    alpha = _committed_checklist(world)["Review Data - Alpha"]
    assert alpha["A3"].value == "SVN Repository:"
    assert alpha["B3"].value.startswith(f"{LINK_BASE}/code/alpha/")
    assert alpha["B5"].value == "#57 SYN-1 timer fix (SUCCESS)"
    assert alpha["A9"].value == "scheduler.c"
    assert alpha["A7"].value == "Filename"


@pytest.mark.parametrize(
    "change",
    [
        lambda wb: setattr(wb["Review Data - Beta"]["A3"], "value", None),
        lambda wb: setattr(
            wb["Review Data - Beta"]["A4"], "value", "  svn repository: "
        ),
        lambda wb: setattr(wb["Review Data - Alpha"]["A5"], "value", "File"),
    ],
    ids=["missing", "repeated", "no header row"],
)
def test_a_checklist_label_missing_or_repeated_is_unavailable(
    world: World, change: Any
):
    """Verify that a checklist label missing or repeated is unavailable."""
    _edit_checklist(world, change)

    _unavailable(world.export(), "Review Checklist template")
    assert world.svn.commits == []


def test_record_field_moved_to_another_row_still_fills(world: World):
    """Verify that the writer fills a Review Record field after it moves."""
    document = _record(world.record)
    table, row = _field_row(document, JIRA_FIELD)
    table.rows[0]._tr.addprevious(row._tr)  # now the table's first row
    document.save(str(world.record))

    world.export()

    filled = _record(world.commit().files[RECORD_FILE])
    table, row = _field_row(filled, JIRA_FIELD)
    assert table.rows[0].cells[0].text == JIRA_FIELD
    assert row.cells[1].text == TICKET


@pytest.mark.parametrize("repeat", [False, True], ids=["missing", "repeated"])
def test_a_record_field_missing_or_repeated_is_unavailable(world: World, repeat: bool):
    """Verify that a record field missing or repeated is unavailable."""
    document = _record(world.record)
    if repeat:
        dates, _ = _field_row(document, "Date opened")
        dates.add_row().cells[0].text = " checklist used "
    else:
        _field_row(document, CHECKLIST_FIELD)[1].cells[0].text = "Something else"
    document.save(str(world.record))

    _unavailable(world.export(), "Review Record template")
    assert world.svn.commits == []


# Repeat export (OI-64) and unknown package.


def test_a_repeat_export_commits_the_same_names_again_with_a_new_revision(
    world: World,
):
    """Verify that a repeat export commits the same names again with a new revision."""
    first = world.export().json()["data"]
    second = world.export().json()["data"]

    assert len(world.svn.commits) == 2
    assert second["folder"] == first["folder"]
    assert second["files"] == first["files"]
    assert int(second["revision"]) == int(first["revision"]) + 1


def test_an_unknown_package_is_not_found(world: World):
    """Verify that an unknown package returns HTTP 404."""
    response = world.client.post("/api/v1/review-packages/rev-none/export")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "REVIEW_PACKAGE_NOT_FOUND"
    assert world.svn.commits == []


# Logging (section 8.2.7).


def test_the_log_line_names_the_outcome_but_no_content_or_path(
    world: World, caplog: pytest.LogCaptureFixture
):
    """Verify that the log line names the outcome but no content or path."""
    with caplog.at_level(logging.INFO, logger="app.cls.export"):
        revision = world.export().json()["data"]["revision"]

    lines = [r.getMessage() for r in caplog.records if r.name == "app.cls.export"]
    assert len(lines) == 1
    assert "outcome=exported" in lines[0] and f"revision={revision}" in lines[0]
    assert "SYNTHETIC_TIMEOUT" not in caplog.text
    assert str(world.checklist) not in caplog.text


# Step 5: opening an exported file (download amendment, 2026-12-05).

CONTENT_TYPES = {
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".diff": "text/plain; charset=utf-8",
}


def _download(w: World, name: str, revision: Any, review_id: str = REVIEW_ID) -> Any:
    """Request a named export artifact at the supplied SVN Revision."""
    path = f"/api/v1/review-packages/{review_id}/export/files/{quote(name, safe='')}"
    query = "" if revision is None else f"?revision={revision}"
    return w.client.get(path + query)


def _error(response: Any, status: int, code: str) -> dict[str, Any]:
    """Assert the expected HTTP status and stable API error code."""
    assert response.status_code == status
    error: dict[str, Any] = response.json()["error"]
    assert error["code"] == code
    return error


def test_each_exported_file_downloads_as_committed(world: World):
    """Verify that each exported file downloads as committed."""
    data = world.export().json()["data"]
    commit = world.commit()

    for name in data["files"]:
        response = _download(world, name, data["revision"])

        assert response.status_code == 200
        assert response.content == commit.files[name]
        assert response.headers["content-type"] == CONTENT_TYPES[Path(name).suffix]
        disposition = response.headers["content-disposition"]
        assert disposition.startswith("attachment;")
        assert f'filename="{name}"' in disposition
        assert f"filename*=UTF-8''{quote(name, safe='')}" in disposition


@pytest.mark.parametrize(
    "name", ["../x", "SYN-2 Review Checklist.xlsx", "unknown.txt", "../../code/x.c"]
)
def test_a_name_not_this_packages_is_not_found_and_svn_is_not_read(
    world: World, name: str
):
    """Reject a filename outside the package export before calling SVN."""
    revision = world.export().json()["data"]["revision"]

    _error(_download(world, name, revision), 404, "EXPORT_FILE_NOT_FOUND")
    assert "read_file" not in world.svn.calls


def test_a_file_absent_at_that_revision_is_not_found(world: World):
    """Verify that a file absent at that revision is not found."""
    revision = int(world.export().json()["data"]["revision"])

    _error(_download(world, CHECKLIST_FILE, revision - 1), 404, "EXPORT_FILE_NOT_FOUND")


@pytest.mark.parametrize(
    "revision", [None, "0", "-1", "abc", "2147483648", "99999999999999999999"]
)
def test_a_missing_or_bad_revision_is_a_validation_failure(
    world: World, revision: str | None
):
    """Verify that a missing or bad revision is a validation failure."""
    world.export()

    _error(_download(world, CHECKLIST_FILE, revision), 422, "VALIDATION_FAILED")
    assert "read_file" not in world.svn.calls


def test_svn_not_answering_a_download_is_unavailable(world: World):
    """Verify that SVN not answering a download is unavailable."""
    revision = world.export().json()["data"]["revision"]
    world.svn.fail_on = {"read_file"}

    error = _error(_download(world, CHECKLIST_FILE, revision), 503, "SVN_UNAVAILABLE")
    assert error["source"] == "SVN"


def test_a_download_for_an_unknown_package_is_not_found(world: World):
    """Verify that a download for an unknown package is not found."""
    response = _download(world, CHECKLIST_FILE, 1, review_id="rev-none")

    _error(response, 404, "REVIEW_PACKAGE_NOT_FOUND")
    assert "read_file" not in world.svn.calls


def test_a_non_latin_1_file_name_downloads_with_an_ascii_fallback(world: World):
    """Verify that a non-Latin-1 file name downloads with an ASCII fallback."""
    world.store(jira_ticket_key="SYN-1€")
    data = world.export().json()["data"]
    name = "SYN-1€ Review Checklist.xlsx"
    assert name in data["files"]

    response = _download(world, name, data["revision"])

    assert response.status_code == 200
    assert response.content == world.commit().files[name]
    disposition = response.headers["content-disposition"]
    assert 'filename="SYN-1? Review Checklist.xlsx"' in disposition
    assert f"filename*=UTF-8''{quote(name, safe='')}" in disposition


@pytest.mark.parametrize("key", ["..", "SYN/1"])
def test_an_unsafe_ticket_key_downloads_nothing(world: World, key: str):
    """Verify that an unsafe ticket key downloads nothing."""
    world.store(jira_ticket_key=key)

    response = _download(world, f"{key} Review Checklist.xlsx", 1)

    _error(response, 404, "EXPORT_FILE_NOT_FOUND")
    assert "read_file" not in world.svn.calls


def test_the_download_log_line_names_the_file_but_not_its_content(
    world: World, caplog: pytest.LogCaptureFixture
):
    """Verify that the download log line names the file but not its content."""
    revision = world.export().json()["data"]["revision"]
    name = f"{TICKET}-shared-tools.diff"

    with caplog.at_level(logging.INFO, logger="app.cls.export"):
        _download(world, name, revision)
        _download(world, "unknown.txt", revision)

    lines = [
        r.getMessage()
        for r in caplog.records
        if r.name == "app.cls.export" and r.getMessage().startswith("download ")
    ]
    assert len(lines) == 2
    assert f"name={name!r}" in lines[0] and "outcome=downloaded" in lines[0]
    assert "code=EXPORT_FILE_NOT_FOUND" in lines[1]
    assert "SYNTHETIC_TIMEOUT" not in caplog.text
