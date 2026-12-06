"""UC-ASS-assess-review-section through the API (design/ass.md, Tests).

Each test gets a fresh store holding the seeded "Notified" package (a real assembly of
the SYN-1 Synthetic Data: one shared file, three alpha files, build #57), a fresh copy
of the sandbox's synthetic Review Checklist template, and a fixed clock (8.2.2, 8.2.10).
"""

import logging
import shutil
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.ass.identity import SYNTHETIC_REVIEWER, caller_identity
from app.ass.router import get_clock
from app.cls.router import get_export_settings
from app.cls.settings import ExportSettings
from app.main import app
from app.rev import fixtures
from app.rev.models import (
    Evidence,
    MissingMaterial,
    Platform,
    ReviewChecklist,
    ReviewChecklistTab,
    ReviewPackage,
    ReviewPackageStatus,
)
from app.rev.repository import ReviewPackageRepository
from app.rev.router import get_repository

REVIEW_ID = fixtures.NOTIFIED_REVIEW_ID
BASE = f"/api/v1/review-packages/{REVIEW_ID}"
SECTIONS = f"{BASE}/review-sections"
NOW = datetime(2026, 12, 5, 3, 0, tzinfo=UTC)
CREATE_TEMPLATES = (
    Path(__file__).resolve().parents[2]
    / "sandbox"
    / "templates"
    / "create_templates.py"
)
CHECKLIST = "synthetic-review-checklist.xlsx"
SHARED_FILE = "tools/shared/branches/SYN-1-timer-fix/src/timer.py"
ALPHA_FILES = [
    "code/alpha/branches/SYN-1-timer-fix/src/scheduler.c",
    "code/alpha/branches/SYN-1-timer-fix/src/scheduler.h",
    "tests/alpha/branches/SYN-1-timer-fix/test_scheduler.c",
]
SECOND_REVIEWER = "Synthetic Reviewer 2"
AUTHOR = "Synthetic Author"


@pytest.fixture(scope="session")
def template_source(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Create the synthetic template fixture used by this module."""
    out = tmp_path_factory.mktemp("templates")
    subprocess.run(
        [sys.executable, str(CREATE_TEMPLATES), "--out", str(out)],
        check=True,
        capture_output=True,
    )
    return out / CHECKLIST


@pytest.fixture(scope="session")
def items(template_source: Path) -> list[str]:
    """The template's ten Checklist Item names, read independently of the code."""
    sheet = load_workbook(template_source)["Review Data - Alpha"]
    return [str(sheet.cell(6, c).value) for c in range(8, 18)]


@dataclass
class World:
    """Bundle assessment routes, fixture data, and helpers for testing Reviewer
    progress.
    """

    client: TestClient
    repository: ReviewPackageRepository
    checklist: Path
    items: list[str]
    caller: list[str]

    def as_caller(self, identity: str) -> None:
        """Set the synthetic actor for subsequent assessment requests."""
        self.caller[0] = identity

    def store(self, **changes: Any) -> ReviewPackage:
        """Seed the repository with a package suited to the assessment scenario."""
        package = self.repository.get(REVIEW_ID)
        assert package is not None
        package = package.model_copy(update=changes)
        self.repository.save(package)
        return package

    def sections(self) -> Any:
        """Fetch the Review Package's section list and follow-up summary."""
        return self.client.get(SECTIONS)

    def section(self, platform: str = "alpha") -> Any:
        """Fetch the selected Platform's Review Section."""
        return self.client.get(f"{SECTIONS}/{platform}")

    def save(self, platform: str = "alpha", **body: Any) -> Any:
        """Submit a Section Assessment through the API."""
        body.setdefault("version", 0)
        return self.client.put(f"{SECTIONS}/{platform}/assessment", json=body)

    def grid(
        self, paths: list[str], answer: str = "Y", skip: int = 0
    ) -> list[dict[str, Any]]:
        """Every path answering every item, except the last ``skip`` items of the first."""
        rows = []
        for n, path in enumerate(paths):
            names = self.items[: len(self.items) - skip] if n == 0 else self.items
            rows.append({"path": path, "answers": {i: answer for i in names}})
        return rows

    def events(self) -> list[Any]:
        """Return the audit events recorded by assessment operations."""
        return [e for e in self.repository.audit_events() if e.review_id == REVIEW_ID]


@pytest.fixture
def world(template_source: Path, items: list[str], tmp_path: Path) -> Iterator[World]:
    """Wire an isolated assessment repository and checklist template into the API."""
    shutil.copy(template_source, tmp_path)
    checklist = tmp_path / CHECKLIST
    repository = ReviewPackageRepository()
    repository.save(fixtures.notified_review_package())
    caller = [SYNTHETIC_REVIEWER]
    app.dependency_overrides[get_repository] = lambda: repository
    app.dependency_overrides[get_export_settings] = lambda: ExportSettings(
        checklist_template=str(checklist)
    )
    app.dependency_overrides[get_clock] = lambda: lambda: NOW
    app.dependency_overrides[caller_identity] = lambda: caller[0]
    try:
        yield World(TestClient(app), repository, checklist, items, caller)
    finally:
        app.dependency_overrides.clear()


def _data(response: Any, status: int = 200) -> Any:
    """Assert the expected success status and unwrap the response data."""
    assert response.status_code == status, response.json()
    return response.json()["data"]


def _error(response: Any, status: int, code: str) -> dict[str, Any]:
    """Assert the expected HTTP status and stable API error code."""
    assert response.status_code == status, response.json()
    error = response.json()["error"]
    assert error["code"] == code
    assert error["source"] is None
    return error


# Main success scenario, steps 1-6.


def test_main_flow_lists_shows_saves_and_moves_on(world: World):
    """Exercise section selection, evidence review, assessment save, and navigation."""
    # Step 1: one unassessed section per checklist tab, shared before alpha.
    listed = _data(world.sections())
    assert [s["platform"] for s in listed["sections"]] == ["shared", "alpha"]
    assert all(s["assessments"] == [] for s in listed["sections"])
    assert listed["needs_follow_up"] is False

    # Step 2: the tab's Checklist Items, Changed Files, Diffs, and preselected build.
    view = _data(world.section("alpha"))
    assert view["checklist_items"] == world.items
    assert [f["path"] for f in view["changed_files"]] == ALPHA_FILES
    assert all(f["revision"] == "1042" for f in view["changed_files"])
    assert {d["platform"] for d in view["diffs"]} == {"alpha"}
    assert {d["category"] for d in view["diffs"]} == {"code", "tests"}
    assert view["preselected_build"] == 57
    assert view["preselected_build_summary"]["result"] == "SUCCESS"
    assert view["alerts"] == []
    assert view["assessment"] is None
    assert view["version"] == 0

    # Steps 4-5: a complete grid with pass.
    saved = _data(world.save(files=world.grid(ALPHA_FILES), result="pass"))
    assert saved["result_applied"] is True
    assert saved["gaps"] == []
    assert saved["assessment"]["version"] == 1
    assert saved["assessment"]["result"] == "pass"
    assert saved["assessment"]["reviewer_identity"] == SYNTHETIC_REVIEWER
    assert saved["assessment"]["updated_at_utc"] == "2026-12-05T03:00:00Z"
    assert saved["progress"] == {"state": "pass", "answered": 30, "total": 30}

    # One Audit Event with the server's clock time.
    [event] = world.events()
    assert event.action == "section assessment saved"
    assert event.actor_identity == SYNTHETIC_REVIEWER
    assert event.result == "alpha: pass"
    assert event.occurred_at_utc == NOW

    # The list shows the section as pass with answered equal to total.
    alpha = _data(world.sections())["sections"][1]
    assert alpha["assessments"] == [
        {
            "reviewer_identity": SYNTHETIC_REVIEWER,
            "state": "pass",
            "answered": 30,
            "total": 30,
        }
    ]

    # Step 6: a second section can then be assessed.
    second = _data(world.save("shared", files=world.grid([SHARED_FILE]), result="pass"))
    assert second["progress"] == {"state": "pass", "answered": 10, "total": 10}
    assert [e.result for e in world.events()] == ["alpha: pass", "shared: pass"]


def test_the_reviewers_saved_assessment_reads_back_with_its_version(world: World):
    """Verify that the Reviewer's saved assessment reads back with its version."""
    _data(world.save(files=world.grid(ALPHA_FILES), result="pass"))
    view = _data(world.section("alpha"))
    assert view["version"] == 1
    assert view["assessment"]["result"] == "pass"
    assert view["assessment"]["files"][0]["answers"][world.items[0]] == "Y"
    assert view["gaps"] == []


# Sections and template drift.


def test_the_section_list_has_only_the_packages_checklist_tabs(world: World):
    """Verify that the section list has only the package's checklist tabs."""
    platforms = [s["platform"] for s in _data(world.sections())["sections"]]
    assert platforms == ["shared", "alpha"]  # beta is in the template, not the package
    _error(world.section("beta"), 404, "REVIEW_SECTION_NOT_FOUND")


def test_a_new_template_item_reopens_a_pass_and_a_removed_one_is_ignored(
    world: World,
):
    """Verify that a new template item reopens a pass and a removed one is ignored."""
    _data(world.save(files=world.grid(ALPHA_FILES), result="pass"))

    book = load_workbook(world.checklist)
    sheet = book["Review Data - Alpha"]
    sheet["H6"] = "Brand new check"  # replaces the first item: one new, one removed
    book.save(world.checklist)

    view = _data(world.section("alpha"))
    assert view["assessment"]["state"] == "in progress"
    assert view["assessment"]["result"] == "pass"  # the stored result is kept
    assert {g["checklist_item"] for g in view["gaps"]} == {"Brand new check"}
    assert len(view["gaps"]) == 3
    entry = _data(world.sections())["sections"][1]["assessments"][0]
    assert entry == {
        "reviewer_identity": SYNTHETIC_REVIEWER,
        "state": "in progress",
        "answered": 27,  # the removed item's answers are not counted
        "total": 30,
    }


# PRE-3.


def test_with_no_template_configured_the_section_is_unavailable(world: World):
    """Verify that with no template configured the section is unavailable."""
    app.dependency_overrides[get_export_settings] = lambda: ExportSettings()
    error = _error(world.section("alpha"), 503, "REVIEW_TEMPLATE_UNAVAILABLE")
    assert "not configured" in error["message"]
    _error(world.sections(), 503, "REVIEW_TEMPLATE_UNAVAILABLE")
    _error(world.save(result=None), 503, "REVIEW_TEMPLATE_UNAVAILABLE")


# 3a, incomplete or stale evidence.


@pytest.mark.parametrize(
    ("changes", "kind"),
    [
        (
            {"missing": [MissingMaterial(path=ALPHA_FILES[1], missing="revision")]},
            "missing_revision",
        ),
        ({"svn_evidence": Evidence.UNAVAILABLE}, "svn_unavailable"),
        ({"svn_evidence": None}, "svn_unavailable"),
        ({"jenkins_evidence": Evidence.UNAVAILABLE}, "jenkins_unavailable"),
        ({"preselected_build": None}, "no_build"),
    ],
)
def test_each_cause_gives_its_alert_and_a_save_still_succeeds(
    world: World, changes: dict[str, Any], kind: str
):
    """Verify that each cause gives its alert and a save still succeeds."""
    world.store(**changes)
    alerts = _data(world.section("alpha"))["alerts"]
    assert [a["kind"] for a in alerts] == [kind]
    assert alerts[0]["detail"]
    _data(world.save(files=world.grid(ALPHA_FILES), result="pass"))


def test_a_missing_revision_in_another_tab_gives_no_alert_here(world: World):
    """Verify that a missing revision in another tab gives no alert here."""
    world.store(missing=[MissingMaterial(path=SHARED_FILE, missing="revision")])
    assert _data(world.section("alpha"))["alerts"] == []
    assert [a["kind"] for a in _data(world.section("shared"))["alerts"]] == [
        "missing_revision"
    ]


def test_a_tab_with_no_files_alerts_and_saves_pass(world: World):
    """Verify that a tab with no files alerts and saves pass."""
    world.store(
        review_checklist=ReviewChecklist(
            tabs=[ReviewChecklistTab(platform=Platform.ALPHA, changed_files=[])]
        )
    )
    assert [a["kind"] for a in _data(world.section("alpha"))["alerts"]] == ["no_files"]
    saved = _data(world.save(result="pass"))
    assert saved["progress"] == {"state": "pass", "answered": 0, "total": 0}


# 4a, defect revealed.


@pytest.mark.parametrize("result", ["fail", "needs follow-up"])
def test_fail_or_needs_follow_up_makes_the_review_need_follow_up(
    world: World, result: str
):
    """Flag the review for follow-up on a fail or needs follow-up result."""
    _data(world.save(files=world.grid(ALPHA_FILES, "N"), result=result))
    assert _data(world.sections())["needs_follow_up"] is True


def test_pass_alone_leaves_follow_up_false(world: World):
    """Keep the review follow-up flag clear when the only section result is pass."""
    _data(world.save(files=world.grid(ALPHA_FILES), result="pass"))
    _data(
        world.save(
            "shared", files=world.grid([SHARED_FILE]), result="deferred", reason="Later"
        )
    )
    assert _data(world.sections())["needs_follow_up"] is False


# 5a, incomplete assessment.


@pytest.mark.parametrize("result", ["pass", "fail", "needs follow-up"])
def test_a_final_result_over_gaps_saves_the_grid_with_no_result(
    world: World, result: str
):
    """Verify that a final result over gaps saves the grid with no result."""
    files = world.grid(ALPHA_FILES, skip=2)
    saved = _data(world.save(files=files, result=result))

    assert saved["result_applied"] is False
    assert saved["gaps"] == [
        {"path": ALPHA_FILES[0], "checklist_item": world.items[-2]},
        {"path": ALPHA_FILES[0], "checklist_item": world.items[-1]},
    ]
    assert saved["assessment"]["result"] is None
    assert saved["assessment"]["files"] == [
        {"path": f["path"], "answers": f["answers"], "comment": None} for f in files
    ]
    assert saved["progress"] == {"state": "in progress", "answered": 28, "total": 30}
    [event] = world.events()
    assert event.result == "alpha: in progress"
    # The gap means nothing follows up yet: the result was not applied.
    assert _data(world.sections())["needs_follow_up"] is False


def test_no_result_saves_as_in_progress(world: World):
    """Verify that no result saves as in progress."""
    saved = _data(world.save(files=world.grid(ALPHA_FILES[:1]), result=None))
    assert saved["result_applied"] is True
    assert saved["progress"]["state"] == "in progress"


def test_deferred_needs_a_reason_and_then_saves_unresolved(world: World):
    """Require a reason for deferral and keep the section unresolved."""
    error = _error(
        world.save(
            files=world.grid(ALPHA_FILES, skip=3), result="deferred", reason="  "
        ),
        422,
        "ASSESSMENT_INVALID",
    )
    assert "reason" in error["message"]
    assert world.events() == []

    saved = _data(
        world.save(
            files=world.grid(ALPHA_FILES, skip=3),
            result="deferred",
            reason=" Waiting on a fix ",
        )
    )
    assert saved["result_applied"] is True
    assert saved["assessment"]["result"] == "deferred"
    assert saved["assessment"]["reason"] == "Waiting on a fix"
    assert saved["progress"]["state"] == "deferred"
    assert world.events()[0].result == "alpha: deferred"


def test_in_progress_and_deferred_are_unresolved_states(world: World):
    """Only pass, fail, and needs follow-up read as resolved results."""
    _data(world.save("shared", files=[], result=None))
    _data(world.save(files=[], result="deferred", reason="Blocked"))
    states = [s["assessments"][0]["state"] for s in _data(world.sections())["sections"]]
    assert states == ["in progress", "deferred"]


# pass over an N (provisional).


def test_a_complete_grid_with_an_n_may_pass(world: World):
    """Verify that a complete grid with an N may pass."""
    files = world.grid(ALPHA_FILES)
    files[1]["answers"][world.items[3]] = "N"
    files[1]["comment"] = "Acceptable: generated header."
    saved = _data(world.save(files=files, result="pass"))
    assert saved["assessment"]["result"] == "pass"
    assert saved["assessment"]["files"][1]["comment"] == "Acceptable: generated header."


# PRE-2.


@pytest.mark.parametrize(
    "status",
    [
        ReviewPackageStatus.IN_PREPARATION,
        ReviewPackageStatus.MATERIALS_ASSEMBLED,
        ReviewPackageStatus.PENDING_BUILD_VALIDATION,
    ],
)
def test_saving_needs_a_notified_package_and_reads_still_work(
    world: World, status: ReviewPackageStatus
):
    """Verify that saving needs a Notified package and reads still work."""
    world.store(status=status)
    error = _error(
        world.save(files=world.grid(ALPHA_FILES), result="pass"),
        409,
        "REVIEW_NOT_OPEN_FOR_ASSESSMENT",
    )
    assert status.value in error["message"]
    assert world.events() == []
    assert world.repository.assessments(REVIEW_ID) == []
    _data(world.sections())
    assert _data(world.section("alpha"))["status"] == status.value


# Invalid grid.


@pytest.mark.parametrize(
    ("files", "result", "words"),
    [
        ([{"path": SHARED_FILE, "answers": {}}], None, "not in the alpha section"),
        ([{"path": ALPHA_FILES[0], "answers": {"Made up": "Y"}}], None, "Made up"),
        (
            [{"path": ALPHA_FILES[0], "answers": {"Traces to ticket": "Yes"}}],
            None,
            '"Yes"',
        ),
        (
            [{"path": ALPHA_FILES[0]}, {"path": ALPHA_FILES[0]}],
            None,
            "listed twice",
        ),
        ([], "approved", '"approved"'),
    ],
)
def test_an_invalid_grid_is_refused_and_nothing_is_saved(
    world: World, files: list[Any], result: str | None, words: str
):
    """Verify that an invalid grid is refused and nothing is saved."""
    error = _error(world.save(files=files, result=result), 422, "ASSESSMENT_INVALID")
    assert words in error["message"]
    assert world.repository.assessments(REVIEW_ID) == []
    assert world.events() == []


def test_item_names_match_ignoring_case_and_are_stored_as_the_template_spells_them(
    world: World,
):
    """Verify that item names match ignoring case and are stored as the template spells
    them.
    """
    files = [{"path": ALPHA_FILES[0], "answers": {" traces TO ticket ": "N/A"}}]
    saved = _data(world.save(files=files))
    assert saved["assessment"]["files"][0]["answers"] == {"Traces to ticket": "N/A"}


# Stale assessment (8.2.8).


def test_a_stale_version_is_refused_and_changes_nothing(world: World):
    """Verify that a stale version is refused and changes nothing."""
    _data(world.save(files=world.grid(ALPHA_FILES), result="pass"))
    _data(world.save(files=world.grid(ALPHA_FILES), result="fail", version=1))

    _error(world.save(files=[], result=None, version=1), 409, "ASSESSMENT_STALE")
    _error(world.save(files=[], result=None, version=0), 409, "ASSESSMENT_STALE")

    [stored] = world.repository.assessments(REVIEW_ID)
    assert (stored.version, stored.result) == (2, "fail")
    assert len(world.events()) == 2


# Two Reviewers.


def test_two_reviewers_each_keep_their_own_assessment(world: World):
    """Verify that two Reviewers each keep their own assessment."""
    _data(world.save(files=world.grid(ALPHA_FILES), result="pass"))
    world.as_caller(SECOND_REVIEWER)
    _data(world.save(files=world.grid(ALPHA_FILES, "N"), result="fail"))

    second = _data(world.section("alpha"))
    assert second["assessment"]["result"] == "fail"
    assert second["version"] == 1
    world.as_caller(SYNTHETIC_REVIEWER)
    first = _data(world.section("alpha"))
    assert first["assessment"]["result"] == "pass"

    for view in (first, second):
        assert {(a["reviewer_identity"], a["result"]) for a in view["assessments"]} == {
            (SYNTHETIC_REVIEWER, "pass"),
            (SECOND_REVIEWER, "fail"),
        }

    world.as_caller(AUTHOR)
    authors_view = _data(world.section("alpha"))
    assert authors_view["assessment"] is None
    assert len(authors_view["assessments"]) == 2
    listed = _data(world.sections())
    assert {a["state"] for a in listed["sections"][1]["assessments"]} == {
        "pass",
        "fail",
    }
    assert listed["needs_follow_up"] is True


# Unknown package or section.


def test_an_unknown_package_is_not_found_on_every_route(world: World):
    """Verify that an unknown package returns HTTP 404 on every route."""
    base = "/api/v1/review-packages/rev-none/review-sections"
    for response in (
        world.client.get(base),
        world.client.get(f"{base}/alpha"),
        world.client.put(f"{base}/alpha/assessment", json={"version": 0}),
    ):
        _error(response, 404, "REVIEW_PACKAGE_NOT_FOUND")


def test_an_unknown_platform_is_section_not_found_not_a_framework_error(
    world: World,
):
    """Return the domain section lookup error for an unrecognized Platform."""
    _error(world.section("gamma"), 404, "REVIEW_SECTION_NOT_FOUND")
    _error(world.save("gamma"), 404, "REVIEW_SECTION_NOT_FOUND")


def test_a_package_with_no_checklist_has_no_sections(world: World):
    """Verify that a package with no checklist has no sections."""
    world.store(review_checklist=None)
    assert _data(world.sections())["sections"] == []
    _error(world.section("alpha"), 404, "REVIEW_SECTION_NOT_FOUND")


# Audit content (8.2.9) and logs (8.2.7).


def test_every_save_inserts_one_event_without_any_entered_text(
    world: World, caplog: pytest.LogCaptureFixture
):
    """Verify that every save inserts one event without any entered text."""
    files = world.grid(ALPHA_FILES, skip=1)
    files[0]["comment"] = "SECRET-COMMENT"
    with caplog.at_level(logging.INFO):
        _data(world.save(files=files, result="deferred", reason="SECRET-REASON"))
        _data(world.save(files=world.grid(ALPHA_FILES), result="pass", version=1))

    events = world.events()
    assert len(events) == 2
    assert len({e.event_id for e in events}) == 2
    assert all(e.event_id.startswith("evt-") for e in events)
    for event in events:
        assert event.actor_identity == SYNTHETIC_REVIEWER
        assert event.review_id == REVIEW_ID
        assert event.occurred_at_utc.tzinfo is not None
        assert event.occurred_at_utc.utcoffset().total_seconds() == 0  # type: ignore[union-attr]
        text = event.model_dump_json()
        assert "SECRET" not in text
        assert '"Y"' not in text
    assert [e.result for e in events] == ["alpha: deferred", "alpha: pass"]
    assert "SECRET" not in caplog.text


# The seeded "Notified" package.


def test_the_application_seeds_a_notified_package_that_can_be_assessed(
    world: World,
):
    """Verify that the application seeds a Notified package that can be assessed."""
    seeded = get_repository().get(REVIEW_ID)  # the store the running Application uses
    assert seeded is not None
    assert seeded.status == ReviewPackageStatus.NOTIFIED
    assert [t.platform for t in seeded.review_checklist.tabs] == ["shared", "alpha"]  # type: ignore[union-attr]
    assert seeded.preselected_build == 57

    # The world's store holds the same seeded package, fresh for this test.
    listed = _data(world.sections())
    assert [s["assessments"] for s in listed["sections"]] == [[], []]
    _data(world.save("shared", files=world.grid([SHARED_FILE]), result="pass"))


def test_a_package_leaving_notified_during_a_save_stores_nothing(
    world: World, monkeypatch: pytest.MonkeyPatch
):
    """PRE-2 passes on the read; the status changes before the write (8.2.8)."""
    save = world.repository.save_assessment

    def status_changes_first(*args: Any, **kwargs: Any) -> Any:
        """Change the package status before the repository attempts the assessment
        write.
        """
        world.store(status=ReviewPackageStatus.MATERIALS_ASSEMBLED)
        return save(*args, **kwargs)

    monkeypatch.setattr(world.repository, "save_assessment", status_changes_first)

    error = _error(
        world.save(files=world.grid(ALPHA_FILES), result="pass"),
        409,
        "REVIEW_NOT_OPEN_FOR_ASSESSMENT",
    )
    assert "Materials assembled" in error["message"]
    assert world.repository.assessments(REVIEW_ID) == []
    assert world.events() == []


def test_a_fail_that_template_drift_reopens_no_longer_needs_follow_up(world: World):
    """Follow-up reads the derived state, so it agrees with the section list."""
    _data(world.save(files=world.grid(ALPHA_FILES, "N"), result="fail"))
    assert _data(world.sections())["needs_follow_up"] is True

    book = load_workbook(world.checklist)
    book["Review Data - Alpha"]["H6"] = "Brand new check"
    book.save(world.checklist)

    listed = _data(world.sections())
    assert listed["sections"][1]["assessments"][0]["state"] == "in progress"
    assert listed["needs_follow_up"] is False
