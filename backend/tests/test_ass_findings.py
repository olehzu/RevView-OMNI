"""UC-ASS-record-findings (design/ass.md, Tests).

Each test gets a fresh store holding the seeded "Notified" package (a real assembly of
the SYN-1 Synthetic Data: one shared file, three alpha files), a fresh copy of the
sandbox's synthetic Review Checklist template, and a fixed clock (8.2.2, 8.2.10).
"""

import logging
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.ass.identity import SYNTHETIC_REVIEWER, caller_identity
from app.ass.models import AuthorPosition, ResolutionStatus, ReviewComment
from app.ass.router import get_clock
from app.cls.router import get_export_settings
from app.cls.settings import ExportSettings
from app.main import app
from app.rev import fixtures
from app.rev.models import AuditEvent, Platform, ReviewPackage, ReviewPackageStatus
from app.rev.repository import CommentCreate, CommentSave, ReviewPackageRepository
from app.rev.router import get_repository

REVIEW_ID = fixtures.NOTIFIED_REVIEW_ID
BASE = f"/api/v1/review-packages/{REVIEW_ID}"
FINDINGS = f"{BASE}/findings"
NOW = datetime(2026, 12, 5, 3, 0, tzinfo=UTC)
CREATE_TEMPLATES = (
    Path(__file__).resolve().parents[2]
    / "sandbox"
    / "templates"
    / "create_templates.py"
)
CHECKLIST = "synthetic-review-checklist.xlsx"
SHARED_FILE = "tools/shared/branches/SYN-1-timer-fix/src/timer.py"
ALPHA_FILE = "code/alpha/branches/SYN-1-timer-fix/src/scheduler.c"
ALPHA_FILES = [
    ALPHA_FILE,
    "code/alpha/branches/SYN-1-timer-fix/src/scheduler.h",
    "tests/alpha/branches/SYN-1-timer-fix/test_scheduler.c",
]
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
    """Bundle the fixture package, repository, and API client for finding tests."""

    client: TestClient
    repository: ReviewPackageRepository
    items: list[str]
    caller: list[str]

    def as_caller(self, identity: str) -> None:
        """Set the synthetic actor for subsequent finding requests."""
        self.caller[0] = identity

    def store(self, **changes: Any) -> ReviewPackage:
        """Seed a Review Package for the finding scenario."""
        package = self.repository.get(REVIEW_ID)
        assert package is not None
        package = package.model_copy(update=changes)
        self.repository.save(package)
        return package

    def follow_up(self) -> bool:
        """Read the package's derived follow-up flag from the section API."""
        return bool(
            _data(self.client.get(f"{BASE}/review-sections"))["needs_follow_up"]
        )

    def save_assessment(self, result: str, answer: str = "Y", version: int = 0) -> None:
        """A complete alpha grid with one answer throughout."""
        files = [
            {"path": p, "answers": {i: answer for i in self.items}} for p in ALPHA_FILES
        ]
        _data(
            self.client.put(
                f"{BASE}/review-sections/alpha/assessment",
                json={"files": files, "result": result, "version": version},
            )
        )

    def events(self) -> list[AuditEvent]:
        """Return the audit events recorded by finding operations."""
        return [e for e in self.repository.audit_events() if e.review_id == REVIEW_ID]


@pytest.fixture
def world(template_source: Path, items: list[str], tmp_path: Path) -> Iterator[World]:
    """Wire an isolated finding repository and checklist template into the API."""
    shutil.copy(template_source, tmp_path)
    repository = ReviewPackageRepository()
    repository.save(fixtures.notified_review_package())
    caller = [SYNTHETIC_REVIEWER]
    app.dependency_overrides[get_repository] = lambda: repository
    app.dependency_overrides[get_export_settings] = lambda: ExportSettings(
        checklist_template=str(tmp_path / CHECKLIST)
    )
    app.dependency_overrides[get_clock] = lambda: lambda: NOW
    app.dependency_overrides[caller_identity] = lambda: caller[0]
    try:
        yield World(TestClient(app), repository, items, caller)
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


def _comment(
    number: int,
    status: ResolutionStatus = ResolutionStatus.OPEN,
    version: int = 1,
    review_id: str = REVIEW_ID,
) -> ReviewComment:
    """Build a finding snapshot for repository-level tests."""
    return ReviewComment(
        review_id=review_id,
        finding_id=f"F-{number}",
        platform=Platform.ALPHA,
        reviewer_identity=SYNTHETIC_REVIEWER,
        description="A synthetic finding.",
        checklist_item=None,
        file_path=None,
        line=None,
        resolution_status=status,
        author_position=None,
        author_response_text=None,
        version=version,
        created_at_utc=NOW,
        updated_at_utc=NOW,
    )


def _event(comment: ReviewComment) -> AuditEvent:
    """Build the audit event associated with a fixture finding."""
    return AuditEvent(
        event_id=f"evt-{comment.finding_id}-{comment.version}",
        actor_identity=SYNTHETIC_REVIEWER,
        action="finding recorded",
        review_id=comment.review_id,
        result=f"{comment.finding_id}: {comment.resolution_status.value}",
        occurred_at_utc=NOW,
    )


def _insert(
    world: World,
    status: ResolutionStatus = ResolutionStatus.OPEN,
    review_id: str = REVIEW_ID,
) -> ReviewComment | None:
    """Create a finding; the store numbers it. None when it was not saved."""
    return world.repository.create_comment(
        _comment(0, status, review_id=review_id),
        _event,
        ReviewPackageStatus.NOTIFIED,
    ).comment


def _edit(world: World, comment: ReviewComment, expected: int) -> CommentSave:
    """Attempt a finding update using the expected stored version."""
    return world.repository.save_comment(
        comment, _event(comment), expected, ReviewPackageStatus.NOTIFIED
    )


# The finding store (trunk): comments(), create_comment(), and save_comment().


def test_the_store_numbers_new_findings_and_lists_them_by_number(world: World):
    """Verify that the store numbers new findings and lists them by number."""
    created = [_insert(world) for _ in range(10)]
    assert [c.finding_id for c in created if c] == [f"F-{n}" for n in range(1, 11)]
    assert all(c is not None and c.version == 1 for c in created)
    listed = [c.finding_id for c in world.repository.comments(REVIEW_ID)]
    assert listed == [f"F-{n}" for n in range(1, 11)]  # F-10 after F-2
    assert world.repository.comments("rev-unknown") == []
    # Each event names the number the store chose.
    assert [e.result for e in world.events()] == [f"F-{n}: open" for n in range(1, 11)]


def test_findings_recorded_at_the_same_moment_get_different_numbers(world: World):
    """Two Reviewers recording at once never share an id, and neither is refused."""
    with ThreadPoolExecutor(max_workers=8) as pool:
        created = list(pool.map(lambda _: _insert(world), range(40)))
    assert all(c is not None for c in created)
    ids = sorted(c.number for c in created if c)
    assert ids == list(range(1, 41))
    assert len(world.events()) == 40


def test_the_duplicate_check_runs_under_the_lock(world: World):
    """3a1 for two identical findings recorded at once: exactly one is saved."""

    def open_matches(stored: list[ReviewComment]) -> list[str]:
        """Return IDs of open findings visible to the duplicate check."""
        return [c.finding_id for c in stored if c.resolution_status == "open"]

    def record(_: int) -> Any:
        """Attempt to record a finding while checking for duplicates."""
        return world.repository.create_comment(
            _comment(0), _event, ReviewPackageStatus.NOTIFIED, open_matches
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = list(pool.map(record, range(40)))
    saved = [o for o in outcomes if o.outcome == CommentCreate.SAVED]
    refused = [o for o in outcomes if o.outcome == CommentCreate.DUPLICATE]
    assert len(saved) == 1 and len(refused) == 39
    assert all(o.duplicates == ["F-1"] and o.comment is None for o in refused)
    assert len(world.repository.comments(REVIEW_ID)) == 1
    assert len(world.events()) == 1


def test_each_review_numbers_its_own_findings(world: World):
    """Verify that each review numbers its own findings."""
    world.repository.save(
        fixtures.notified_review_package().model_copy(update={"review_id": "rev-other"})
    )
    _insert(world)
    other = _insert(world, review_id="rev-other")
    assert other is not None and other.finding_id == "F-1"


def test_the_store_refuses_a_stale_or_unknown_edit_and_saves_nothing(world: World):
    """Verify that the store refuses a stale or unknown edit and saves nothing."""
    first = _insert(world)
    assert first is not None
    edited = first.model_copy(update={"version": 2, "description": "Edited."})
    assert _edit(world, edited, expected=2) == CommentSave.STALE
    unknown = first.model_copy(update={"finding_id": "F-9", "version": 1})
    assert _edit(world, unknown, expected=0) == CommentSave.STALE
    assert _edit(world, edited, expected=1) == CommentSave.SAVED
    [stored] = world.repository.comments(REVIEW_ID)
    assert (stored.version, stored.description) == (2, "Edited.")
    assert len(world.events()) == 2


def test_the_store_saves_no_finding_outside_the_open_status(world: World):
    """Verify that the store saves no finding outside the open status."""
    first = _insert(world)
    assert first is not None
    world.store(status=ReviewPackageStatus.MATERIALS_ASSEMBLED)
    refused = world.repository.create_comment(
        _comment(0), _event, ReviewPackageStatus.NOTIFIED
    )
    assert refused.outcome == CommentCreate.NOT_OPEN
    assert refused.comment is None
    assert _insert(world, review_id="rev-unknown") is None
    edited = first.model_copy(update={"version": 2})
    assert _edit(world, edited, expected=1) == CommentSave.NOT_OPEN
    assert [c.version for c in world.repository.comments(REVIEW_ID)] == [1]
    assert len(world.events()) == 1


def test_the_store_hands_out_copies(world: World):
    """Verify that the store hands out copies."""
    draft = _comment(0)
    created = world.repository.create_comment(
        draft, _event, ReviewPackageStatus.NOTIFIED
    ).comment
    assert created is not None
    draft.description = "changed after saving"
    created.description = "changed after creating"
    [stored] = world.repository.comments(REVIEW_ID)
    stored.description = "changed after reading"
    assert world.repository.comments(REVIEW_ID)[0].description == "A synthetic finding."


# needs_follow_up counts findings (step 5, 5a2).


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (ResolutionStatus.OPEN, True),
        (ResolutionStatus.DISPUTED, True),
        (ResolutionStatus.CONCURRED, False),
    ],
)
def test_an_open_or_disputed_finding_makes_the_review_need_follow_up(
    world: World, status: ResolutionStatus, expected: bool
):
    """Verify that an open or disputed finding makes the review need follow-up."""
    assert world.follow_up() is False
    _insert(world, status)
    assert world.follow_up() is expected


def test_a_concurred_finding_leaves_a_failed_section_needing_follow_up(world: World):
    """Verify that a concurred finding leaves a failed section needing follow-up."""
    _insert(world, ResolutionStatus.CONCURRED)
    world.save_assessment("pass")
    assert world.follow_up() is False
    world.save_assessment("fail", answer="N", version=1)
    assert world.follow_up() is True


def test_another_reviews_findings_do_not_count(world: World):
    """Verify that another review's findings do not count."""
    other = fixtures.notified_review_package().model_copy(
        update={"review_id": "rev-other"}
    )
    world.repository.save(other)
    _insert(world, review_id="rev-other")
    assert world.follow_up() is False


# The finding API (FindingService and the routes).


def _record(world: World, **body: Any) -> Any:
    """Create a finding through the API using the supplied request fields."""
    body.setdefault("platform", "alpha")
    body.setdefault("description", "The timer resets twice.")
    return world.client.post(FINDINGS, json=body)


def _patch(world: World, finding_id: str, **body: Any) -> Any:
    """Send a partial finding update through the API."""
    body.setdefault("version", 1)
    return world.client.patch(f"{FINDINGS}/{finding_id}", json=body)


def _respond(world: World, finding_id: str, **body: Any) -> Any:
    """Submit an Author Response through the API."""
    body.setdefault("version", 1)
    return world.client.put(f"{FINDINGS}/{finding_id}/author-response", json=body)


def _listed(world: World, platform: str | None = None) -> list[dict[str, Any]]:
    """Read findings through the API with an optional Platform filter."""
    params = {"platform": platform} if platform else None
    return list(_data(world.client.get(FINDINGS, params=params))["findings"])


# Main success scenario, steps 1-5.


def test_main_flow_records_a_finding_and_the_review_needs_follow_up(world: World):
    """Record a finding through the API and verify that the review needs follow-up."""
    assert world.follow_up() is False
    item = world.items[0]
    created = _data(
        _record(
            world,
            description="  The timer resets twice.  ",
            checklist_item=item,
            file_path=ALPHA_FILE,
            line=" 40-48 ",
        ),
        201,
    )
    assert created["finding_id"] == "F-1"
    assert created["review_id"] == REVIEW_ID
    assert created["platform"] == "alpha"  # step 4: the selected section
    assert created["reviewer_identity"] == SYNTHETIC_REVIEWER
    assert created["description"] == "The timer resets twice."
    assert (created["checklist_item"], created["file_path"], created["line"]) == (
        item,
        ALPHA_FILE,
        "40-48",
    )
    assert created["resolution_status"] == "open"
    assert created["author_position"] is None
    assert created["version"] == 1
    assert created["created_at_utc"] == "2026-12-05T03:00:00Z"

    [event] = world.events()
    assert event.action == "finding recorded"
    assert event.actor_identity == SYNTHETIC_REVIEWER
    assert event.result == "F-1: open"
    assert event.occurred_at_utc == NOW

    assert _listed(world) == [created]
    assert world.follow_up() is True  # step 5


def test_findings_list_by_id_and_filter_by_section(world: World):
    """Verify that findings list by ID and filter by section."""
    _data(_record(world), 201)
    _data(_record(world, platform="shared", file_path=SHARED_FILE), 201)
    _data(_record(world, file_path=ALPHA_FILE), 201)
    assert [f["finding_id"] for f in _listed(world)] == ["F-1", "F-2", "F-3"]
    assert [f["finding_id"] for f in _listed(world, "alpha")] == ["F-1", "F-3"]
    assert [f["finding_id"] for f in _listed(world, "shared")] == ["F-2"]
    _error(
        world.client.get(FINDINGS, params={"platform": "beta"}),
        404,
        "REVIEW_SECTION_NOT_FOUND",
    )
    _error(
        world.client.get(FINDINGS, params={"platform": "gamma"}),
        404,
        "REVIEW_SECTION_NOT_FOUND",
    )


# 2a: no exact file or line.


def test_a_general_finding_saves_but_a_line_needs_its_file(world: World):
    """Verify that a general finding saves but a line needs its file."""
    general = _data(_record(world), 201)
    assert (general["checklist_item"], general["file_path"], general["line"]) == (
        None,
        None,
        None,
    )
    error = _error(_record(world, line="42"), 422, "FINDING_INVALID")
    assert "line needs the file" in error["message"]
    assert len(_listed(world)) == 1


# 3a: a possible duplicate.


def test_a_duplicate_is_refused_then_merged_or_kept_separate(world: World):
    """Verify that a duplicate is refused then merged or kept separate."""
    item = world.items[1]
    _data(_record(world, file_path=ALPHA_FILE, checklist_item=item), 201)

    # 3a1: same section, file, and item (named ignoring case); nothing saved.
    error = _error(
        _record(world, file_path=ALPHA_FILE, checklist_item=item.upper()),
        409,
        "FINDING_POSSIBLE_DUPLICATE",
    )
    assert "F-1" in error["message"]
    assert len(_listed(world)) == 1
    assert len(world.events()) == 1

    # 3a2, merge: the Reviewer edits the existing finding.
    merged = _data(_patch(world, "F-1", description="Resets twice; also leaks."))
    assert merged["description"] == "Resets twice; also leaks."
    assert merged["version"] == 2
    assert merged["checklist_item"] == item  # unsent fields are kept

    # 3a2, keep separate: POST again with confirm_new.
    second = _data(
        _record(world, file_path=ALPHA_FILE, checklist_item=item, confirm_new=True),
        201,
    )
    assert second["finding_id"] == "F-2"
    assert [e.result for e in world.events()] == ["F-1: open", "F-1: open", "F-2: open"]
    assert [e.action for e in world.events()] == [
        "finding recorded",
        "finding edited",
        "finding recorded",
    ]


def test_a_general_finding_matches_another_general_one(world: World):
    """Verify that a general finding matches another general one."""
    _data(_record(world), 201)
    one = _error(_record(world), 409, "FINDING_POSSIBLE_DUPLICATE")
    assert one["message"].startswith("F-1 is open in the alpha section")
    # A different file, item, or section is not a match.
    _data(_record(world, file_path=ALPHA_FILE), 201)
    _data(_record(world, checklist_item=world.items[0]), 201)
    _data(_record(world, platform="shared"), 201)
    # Every open match is named.
    _data(_record(world, confirm_new=True), 201)
    two = _error(_record(world), 409, "FINDING_POSSIBLE_DUPLICATE")
    assert two["message"].startswith("F-1, F-5 are open in the alpha section")


def test_a_finding_the_author_answered_is_not_a_duplicate(world: World):
    """Verify that a finding the Author answered is not a duplicate."""
    _data(_record(world, file_path=ALPHA_FILE), 201)
    world.as_caller(AUTHOR)
    _data(_respond(world, "F-1", position="concur", text="Will fix."))
    world.as_caller(SYNTHETIC_REVIEWER)
    assert _data(_record(world, file_path=ALPHA_FILE), 201)["finding_id"] == "F-2"


def test_an_edit_can_clear_a_reference_but_not_leave_a_line_without_a_file(
    world: World,
):
    """Verify that an edit can clear a reference but not leave a line without a file."""
    _data(_record(world, file_path=ALPHA_FILE, line="42"), 201)
    error = _error(_patch(world, "F-1", file_path=None), 422, "FINDING_INVALID")
    assert "line needs the file" in error["message"]
    cleared = _data(_patch(world, "F-1", file_path=None, line=None))
    assert (cleared["file_path"], cleared["line"]) == (None, None)
    _error(_patch(world, "F-1", description="  ", version=2), 422, "FINDING_INVALID")
    _error(_patch(world, "F-1", description=None, version=2), 422, "FINDING_INVALID")


# 5a: the Author concurs or disputes.


@pytest.mark.parametrize(
    ("position", "status", "follow_up"),
    [("concur", "concurred", False), ("dispute", "disputed", True)],
)
def test_the_author_response_sets_the_disposition_and_the_finding_stays(
    world: World, position: str, status: str, follow_up: bool
):
    """Verify that the Author response sets the disposition and the finding stays."""
    _data(_record(world, file_path=ALPHA_FILE), 201)
    world.as_caller(AUTHOR)
    answered = _data(_respond(world, "F-1", position=position, text=" My reply. "))
    assert answered["resolution_status"] == status
    assert answered["author_position"] == position
    assert answered["author_response_text"] == "My reply."
    assert answered["version"] == 2

    # 5a1: still listed, with its disposition.
    [listed] = _listed(world)
    assert listed == answered
    # 5a2: a disputed finding keeps the review open for follow-up.
    assert world.follow_up() is follow_up
    [_, event] = world.events()
    assert event.action == "author response recorded"
    assert event.actor_identity == AUTHOR
    assert event.result == f"F-1: {status}"


@pytest.mark.parametrize(
    "body",
    [
        {"text": "No position."},
        {"position": "agree", "text": "Unknown position."},
        {"position": "dispute", "text": "   "},
        {"position": "dispute"},
    ],
)
def test_an_author_response_needs_a_position_and_text(
    world: World, body: dict[str, Any]
):
    """Verify that an Author Response needs a position and text."""
    _data(_record(world), 201)
    world.as_caller(AUTHOR)
    _error(_respond(world, "F-1", **body), 422, "FINDING_INVALID")
    assert _listed(world)[0]["resolution_status"] == "open"


def test_a_stale_version_is_refused_and_changes_nothing(world: World):
    """Verify that a stale version is refused and changes nothing."""
    _data(_record(world), 201)
    _data(_patch(world, "F-1", description="Edited once."))
    _error(_patch(world, "F-1", description="Lost edit."), 409, "FINDING_STALE")
    world.as_caller(AUTHOR)
    _error(
        _respond(world, "F-1", position="dispute", text="Late.", version=1),
        409,
        "FINDING_STALE",
    )
    [finding] = _listed(world)
    assert (finding["description"], finding["version"]) == ("Edited once.", 2)
    assert finding["resolution_status"] == "open"
    assert len(world.events()) == 2


def _after_the_read(
    world: World, monkeypatch: pytest.MonkeyPatch, change: Callable[[], CommentSave]
) -> None:
    """Run ``change`` once, after the service has read the finding and before it
    saves its replacement: the interleaving the locked version check must catch."""
    read = world.repository.comments

    def read_then_change(review_id: str) -> list[ReviewComment]:
        """Change the stored finding after returning an earlier snapshot to the caller."""
        found = read(review_id)
        monkeypatch.setattr(world.repository, "comments", read)
        assert change() == CommentSave.SAVED
        return found

    monkeypatch.setattr(world.repository, "comments", read_then_change)


def test_an_edit_naming_a_newer_version_cannot_erase_an_author_response(
    world: World, monkeypatch: pytest.MonkeyPatch
):
    """Review of #76: the edit reads F-1 at version 1 and claims version 2; the
    Author concurs in between, which makes the stored version 2."""
    _data(_record(world), 201)
    [stored] = world.repository.comments(REVIEW_ID)
    concurred = stored.model_copy(
        update={
            "resolution_status": ResolutionStatus.CONCURRED,
            "author_position": AuthorPosition.CONCUR,
            "author_response_text": "Agreed.",
            "version": 2,
        }
    )
    _after_the_read(world, monkeypatch, lambda: _edit(world, concurred, 1))
    _error(
        _patch(world, "F-1", description="Stale edit.", version=2),
        409,
        "FINDING_STALE",
    )
    [finding] = _listed(world)
    assert finding["resolution_status"] == "concurred"
    assert finding["author_response_text"] == "Agreed."
    assert (finding["description"], finding["version"]) == (stored.description, 2)


def test_a_response_naming_a_newer_version_cannot_undo_an_edit(
    world: World, monkeypatch: pytest.MonkeyPatch
):
    """Verify that a response naming a newer version cannot undo an edit."""
    _data(_record(world), 201)
    [stored] = world.repository.comments(REVIEW_ID)
    edited = stored.model_copy(update={"description": "Edited.", "version": 2})
    _after_the_read(world, monkeypatch, lambda: _edit(world, edited, 1))
    world.as_caller(AUTHOR)
    _error(
        _respond(world, "F-1", position="concur", text="Stale.", version=2),
        409,
        "FINDING_STALE",
    )
    [finding] = _listed(world)
    assert (finding["description"], finding["version"]) == ("Edited.", 2)
    assert finding["resolution_status"] == "open"
    assert finding["author_response_text"] is None


# Findings outside "Notified", or after the Author has responded.


def test_findings_need_a_notified_package_and_reads_still_work(world: World):
    """Verify that findings need a Notified package and reads still work."""
    _data(_record(world), 201)
    world.store(status=ReviewPackageStatus.MATERIALS_ASSEMBLED)
    error = _error(_record(world), 409, "REVIEW_NOT_OPEN_FOR_ASSESSMENT")
    assert "Materials assembled" in error["message"]
    _error(_patch(world, "F-1", description="x"), 409, "REVIEW_NOT_OPEN_FOR_ASSESSMENT")
    _error(
        _respond(world, "F-1", position="concur", text="x"),
        409,
        "REVIEW_NOT_OPEN_FOR_ASSESSMENT",
    )
    assert [f["version"] for f in _listed(world)] == [1]
    assert len(world.events()) == 1


def test_the_package_status_is_checked_before_the_section(world: World):
    """Verify that the package status is checked before the section."""
    world.store(status=ReviewPackageStatus.MATERIALS_ASSEMBLED)
    _error(_record(world, platform="beta"), 409, "REVIEW_NOT_OPEN_FOR_ASSESSMENT")
    _error(_record(world, platform="gamma"), 404, "REVIEW_SECTION_NOT_FOUND")


def test_an_answered_finding_cannot_be_edited_but_the_author_may_change_position(
    world: World,
):
    """Verify that an answered finding cannot be edited but the Author may change
    position.
    """
    _data(_record(world), 201)
    world.as_caller(AUTHOR)
    _data(_respond(world, "F-1", position="concur", text="Will fix."))
    world.as_caller(SYNTHETIC_REVIEWER)
    _error(_patch(world, "F-1", description="x", version=2), 409, "FINDING_NOT_OPEN")
    world.as_caller(AUTHOR)
    changed = _data(
        _respond(world, "F-1", position="dispute", text="On reflection, no.", version=2)
    )
    assert changed["resolution_status"] == "disputed"
    assert world.follow_up() is True


def test_a_package_leaving_notified_during_a_record_stores_nothing(
    world: World, monkeypatch: pytest.MonkeyPatch
):
    """PRE-1 passes on the read; the status changes before the write (8.2.8)."""
    create = world.repository.create_comment

    def status_changes_first(*args: Any, **kwargs: Any) -> Any:
        """Change the package status before the repository attempts to insert a finding."""
        world.store(status=ReviewPackageStatus.MATERIALS_ASSEMBLED)
        return create(*args, **kwargs)

    monkeypatch.setattr(world.repository, "create_comment", status_changes_first)
    _error(_record(world), 409, "REVIEW_NOT_OPEN_FOR_ASSESSMENT")
    assert world.repository.comments(REVIEW_ID) == []
    assert world.events() == []


# Invalid findings and unknown ids.


@pytest.mark.parametrize(
    ("body", "problem"),
    [
        ({"description": "   "}, "needs a description"),
        ({"description": None}, "needs a description"),
        ({"file_path": SHARED_FILE}, "not in the alpha section"),
        ({"checklist_item": "Not a real item"}, "not a Checklist Item"),
    ],
)
def test_an_invalid_finding_is_refused_and_nothing_is_saved(
    world: World, body: dict[str, Any], problem: str
):
    """Verify that an invalid finding is refused and nothing is saved."""
    error = _error(_record(world, **body), 422, "FINDING_INVALID")
    assert problem in error["message"]
    assert _listed(world) == []
    assert world.events() == []


def test_a_checklist_item_is_stored_as_the_template_spells_it(world: World):
    """Verify that a checklist item is stored as the template spells it."""
    created = _data(_record(world, checklist_item=f"  {world.items[2].lower()} "), 201)
    assert created["checklist_item"] == world.items[2]


def test_an_unknown_finding_section_or_package_is_not_found(world: World):
    """Verify that an unknown finding section or package is not found."""
    _error(_patch(world, "F-9", description="x"), 404, "FINDING_NOT_FOUND")
    _error(
        _respond(world, "F-9", position="concur", text="x"), 404, "FINDING_NOT_FOUND"
    )
    _error(_record(world, platform="beta"), 404, "REVIEW_SECTION_NOT_FOUND")
    _error(_record(world, platform="gamma"), 404, "REVIEW_SECTION_NOT_FOUND")
    unknown = "/api/v1/review-packages/rev-unknown/findings"
    for response in (
        world.client.get(unknown),
        world.client.post(unknown, json={"platform": "alpha", "description": "x"}),
        world.client.patch(f"{unknown}/F-1", json={"version": 1}),
        world.client.put(
            f"{unknown}/F-1/author-response",
            json={"position": "concur", "text": "x", "version": 1},
        ),
    ):
        _error(response, 404, "REVIEW_PACKAGE_NOT_FOUND")


def test_a_checklist_item_needs_the_template_and_a_general_finding_does_not(
    world: World,
):
    """Verify that a checklist item needs the template and a general finding does not."""
    app.dependency_overrides[get_export_settings] = lambda: ExportSettings()
    _error(
        _record(world, checklist_item=world.items[0]),
        503,
        "REVIEW_TEMPLATE_UNAVAILABLE",
    )
    _data(_record(world, file_path=ALPHA_FILE), 201)
    # An edit that leaves the item alone needs no template either.
    _data(_patch(world, "F-1", description="Reworded."))


def test_an_edit_that_sends_the_stored_item_back_needs_no_template(world: World):
    """The page sends every field; only a changed item is checked."""
    item = world.items[0]
    _data(_record(world, checklist_item=item, file_path=ALPHA_FILE), 201)
    app.dependency_overrides[get_export_settings] = lambda: ExportSettings()
    edited = _data(
        _patch(
            world,
            "F-1",
            description="Reworded.",
            checklist_item=f" {item} ",
            file_path=ALPHA_FILE,
            line=None,
        )
    )
    assert (edited["description"], edited["checklist_item"]) == ("Reworded.", item)
    # A changed item is still checked, so it needs the template.
    _error(
        _patch(world, "F-1", checklist_item=world.items[1], version=2),
        503,
        "REVIEW_TEMPLATE_UNAVAILABLE",
    )


# Audit content (8.2.9) and logs (8.2.7).


def test_every_change_inserts_one_event_without_any_entered_text(
    world: World, caplog: pytest.LogCaptureFixture
):
    """Verify that every change inserts one event without any entered text."""
    with caplog.at_level(logging.INFO):
        _data(
            _record(world, description="SECRET-DESCRIPTION", file_path=ALPHA_FILE),
            201,
        )
        _data(_patch(world, "F-1", description="SECRET-EDIT", line="SECRET-LINE"))
        world.as_caller(AUTHOR)
        _data(
            _respond(
                world, "F-1", position="dispute", text="SECRET-RESPONSE", version=2
            )
        )
        world.as_caller(SYNTHETIC_REVIEWER)
        _error(
            _record(world, description="SECRET-REFUSED", line="9"),
            422,
            "FINDING_INVALID",
        )

    events = world.events()
    assert [e.result for e in events] == ["F-1: open", "F-1: open", "F-1: disputed"]
    assert [e.actor_identity for e in events] == [
        SYNTHETIC_REVIEWER,
        SYNTHETIC_REVIEWER,
        AUTHOR,
    ]
    assert len({e.event_id for e in events}) == 3
    for event in events:
        assert event.event_id.startswith("evt-")
        assert event.review_id == REVIEW_ID
        assert event.occurred_at_utc.utcoffset().total_seconds() == 0  # type: ignore[union-attr]
        assert "SECRET" not in event.model_dump_json()
        assert ALPHA_FILE not in event.model_dump_json()
    assert "SECRET" not in caplog.text
    # Every route logs the Platform the same way, so one search finds them all.
    lines = [r.getMessage() for r in caplog.records if r.name == "app.ass.findings"]
    assert [line.split(" outcome=")[1].split(" ")[0] for line in lines] == [
        "recorded",
        "edited",
        "disputed",
        "refused",
    ]
    assert all("platform='alpha'" in line for line in lines)
    assert "finding_id='F-1'" in caplog.text
