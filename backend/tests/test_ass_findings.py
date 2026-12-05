"""UC-ASS-record-findings (design/ass.md, Tests).

Each test gets a fresh store holding the seeded "Notified" package (a real assembly of
the SYN-1 Synthetic Data: one shared file, three alpha files), a fresh copy of the
sandbox's synthetic Review Checklist template, and a fixed clock (8.2.2, 8.2.10).
"""

import shutil
import subprocess
import sys
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.ass.identity import SYNTHETIC_REVIEWER, caller_identity
from app.ass.models import ResolutionStatus, ReviewComment
from app.ass.router import get_clock
from app.cls.router import get_export_settings
from app.cls.settings import ExportSettings
from app.main import app
from app.rev import fixtures
from app.rev.models import AuditEvent, Platform, ReviewPackage, ReviewPackageStatus
from app.rev.repository import CommentSave, ReviewPackageRepository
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
    client: TestClient
    repository: ReviewPackageRepository
    items: list[str]
    caller: list[str]

    def as_caller(self, identity: str) -> None:
        self.caller[0] = identity

    def store(self, **changes: Any) -> ReviewPackage:
        package = self.repository.get(REVIEW_ID)
        assert package is not None
        package = package.model_copy(update=changes)
        self.repository.save(package)
        return package

    def follow_up(self) -> bool:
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
        return [e for e in self.repository.audit_events() if e.review_id == REVIEW_ID]


@pytest.fixture
def world(template_source: Path, items: list[str], tmp_path: Path) -> Iterator[World]:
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
    assert response.status_code == status, response.json()
    return response.json()["data"]


def _error(response: Any, status: int, code: str) -> dict[str, Any]:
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
    """Create a finding; the store numbers it."""
    return world.repository.create_comment(
        _comment(0, status, review_id=review_id),
        _event,
        ReviewPackageStatus.NOTIFIED,
    )


def _edit(world: World, comment: ReviewComment, expected: int) -> CommentSave:
    return world.repository.save_comment(
        comment, _event(comment), expected, ReviewPackageStatus.NOTIFIED
    )


# The finding store (trunk): comments(), create_comment(), and save_comment().


def test_the_store_numbers_new_findings_and_lists_them_by_number(world: World):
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


def test_each_review_numbers_its_own_findings(world: World):
    world.repository.save(
        fixtures.notified_review_package().model_copy(update={"review_id": "rev-other"})
    )
    _insert(world)
    other = _insert(world, review_id="rev-other")
    assert other is not None and other.finding_id == "F-1"


def test_the_store_refuses_a_stale_or_unknown_edit_and_saves_nothing(world: World):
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
    first = _insert(world)
    assert first is not None
    world.store(status=ReviewPackageStatus.MATERIALS_ASSEMBLED)
    assert _insert(world) is None
    assert _insert(world, review_id="rev-unknown") is None
    edited = first.model_copy(update={"version": 2})
    assert _edit(world, edited, expected=1) == CommentSave.NOT_OPEN
    assert [c.version for c in world.repository.comments(REVIEW_ID)] == [1]
    assert len(world.events()) == 1


def test_the_store_hands_out_copies(world: World):
    draft = _comment(0)
    created = world.repository.create_comment(
        draft, _event, ReviewPackageStatus.NOTIFIED
    )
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
    assert world.follow_up() is False
    _insert(world, status)
    assert world.follow_up() is expected


def test_a_concurred_finding_leaves_a_failed_section_needing_follow_up(world: World):
    _insert(world, ResolutionStatus.CONCURRED)
    world.save_assessment("pass")
    assert world.follow_up() is False
    world.save_assessment("fail", answer="N", version=1)
    assert world.follow_up() is True


def test_another_reviews_findings_do_not_count(world: World):
    other = fixtures.notified_review_package().model_copy(
        update={"review_id": "rev-other"}
    )
    world.repository.save(other)
    _insert(world, review_id="rev-other")
    assert world.follow_up() is False
