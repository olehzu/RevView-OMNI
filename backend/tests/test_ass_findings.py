"""UC-ASS-record-findings (design/ass.md, Tests).

Each test gets a fresh store holding the seeded "Notified" package (a real assembly of
the SYN-1 Synthetic Data: one shared file, three alpha files), a fresh copy of the
sandbox's synthetic Review Checklist template, and a fixed clock (8.2.2, 8.2.10).
"""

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


def _event(review_id: str = REVIEW_ID) -> AuditEvent:
    return AuditEvent(
        event_id="evt-test",
        actor_identity=SYNTHETIC_REVIEWER,
        action="finding recorded",
        review_id=review_id,
        result="F-1: open",
        occurred_at_utc=NOW,
    )


def _insert(world: World, comment: ReviewComment, expected: int = 0) -> CommentSave:
    return world.repository.save_comment(
        comment, _event(comment.review_id), expected, ReviewPackageStatus.NOTIFIED
    )


# The finding store (trunk): comments() and save_comment().


def test_the_store_lists_a_reviews_findings_by_number(world: World):
    for n in (2, 10, 1):
        assert _insert(world, _comment(n)) == CommentSave.SAVED
    assert [c.finding_id for c in world.repository.comments(REVIEW_ID)] == [
        "F-1",
        "F-2",
        "F-10",
    ]
    assert world.repository.comments("rev-unknown") == []
    assert len(world.events()) == 3


def test_the_store_refuses_a_stale_version_or_a_taken_id_and_saves_nothing(
    world: World,
):
    assert _insert(world, _comment(1)) == CommentSave.SAVED
    assert _insert(world, _comment(1)) == CommentSave.STALE  # the id is taken
    assert _insert(world, _comment(1, version=3), expected=2) == CommentSave.STALE
    assert _insert(world, _comment(1, version=2), expected=1) == CommentSave.SAVED
    [stored] = world.repository.comments(REVIEW_ID)
    assert stored.version == 2
    assert len(world.events()) == 2


def test_the_store_saves_no_finding_outside_the_open_status(world: World):
    world.store(status=ReviewPackageStatus.MATERIALS_ASSEMBLED)
    assert _insert(world, _comment(1)) == CommentSave.NOT_OPEN
    assert _insert(world, _comment(1, review_id="rev-unknown")) == CommentSave.NOT_OPEN
    assert world.repository.comments(REVIEW_ID) == []
    assert world.events() == []


def test_the_store_hands_out_copies(world: World):
    comment = _comment(1)
    _insert(world, comment)
    comment.description = "changed after saving"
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
    _insert(world, _comment(1, status))
    assert world.follow_up() is expected


def test_a_concurred_finding_leaves_a_failed_section_needing_follow_up(world: World):
    _insert(world, _comment(1, ResolutionStatus.CONCURRED))
    world.save_assessment("pass")
    assert world.follow_up() is False
    world.save_assessment("fail", answer="N", version=1)
    assert world.follow_up() is True


def test_another_reviews_findings_do_not_count(world: World):
    other = fixtures.notified_review_package().model_copy(
        update={"review_id": "rev-other"}
    )
    world.repository.save(other)
    _insert(world, _comment(1, review_id="rev-other"))
    assert world.follow_up() is False
