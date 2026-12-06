"""UC-CLS-export-review-artifacts: steps 2 to 5 and extensions 2a, 2b, 3a, 3b, and 4a
(design/cls.md).

The checks run in the use case's order, and both documents are generated before the
one SVN call, so a 2b, 3a, or 3b failure never reaches SVN.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from threading import RLock

from app.cls.checklist import ChecklistWriter
from app.cls.closure_models import ClosureContent
from app.cls.errors import (
    ExportFileNotFound,
    ExportGenerationFailed,
    ExportIncomplete,
    ReviewPackageNotExportable,
)
from app.cls.record import RecordWriter
from app.cls.templates import TemplateStore
from app.errors import AppError
from app.integration.common import IntegrationRefused, IntegrationUnavailable
from app.integration.svn import SvnAdapter
from app.rev.assembly import ReviewPackageNotFound
from app.rev.models import Category, Diff, Platform, ReviewPackage, ReviewPackageStatus
from app.rev.repository import ReviewPackageRepository

logger = logging.getLogger(__name__)

# One export at a time, so two clicks cannot interleave commits to one folder (8.2.8).
# Reentrant, because ``export`` holds it around ``commit``, which takes it too.
_export_lock = RLock()

EXPORT_ROOT = "reviews"  # fixed by the use case, not a setting


@dataclass(frozen=True)
class ExportResult:
    """Describe the committed SVN folder, its link and Revision, and its artifact names."""

    folder: str
    folder_link: str
    revision: str
    files: list[str]


def checklist_name(ticket: str) -> str:
    """Build the Review Checklist filename from the Jira Ticket key."""
    return f"{ticket} Review Checklist.xlsx"  # provisional, OI-66


def record_name(prefix: str, ticket: str) -> str:
    """Build the Review Record filename from the configured prefix and Jira Ticket key."""
    return f"{prefix}-RR-{ticket}.docx"


def diff_name(ticket: str, diff: Diff) -> str:
    """Build the Diff filename from the Jira Ticket key, Platform, and Category."""
    return f"{ticket}-{diff.platform.value}-{diff.category.value}.diff"


def known_diff_names(ticket: str) -> set[str]:
    """The nine Diff names ``<ticket>-<platform>-<category>.diff`` any package for this
    Jira Ticket can produce (BR-review-nine-parts), built, not pattern-matched."""
    return {
        f"{ticket}-{platform.value}-{category.value}.diff"
        for platform in Platform
        for category in Category
    }


def _ticket_key_problem(key: str) -> str | None:
    """Why the key cannot name one folder under ``reviews/``, or ``None``.

    ``@`` is refused because SVN reads it as a peg revision (SI-svn-write).
    """
    if not key:
        return "The review package has no Jira Ticket key."
    if (
        key in (".", "..")
        or any(c in key for c in "/\\@")
        or any(c.isspace() or ord(c) < 32 for c in key)
    ):
        return f"The Jira Ticket key {key!r} cannot name an SVN folder."
    return None


def _check_complete(package: ReviewPackage) -> None:
    """3a: what the export requires; blank Reviewer fields never block (3a4)."""
    problem = _ticket_key_problem(package.jira_ticket_key)
    if problem:
        raise ExportIncomplete(problem)
    if not package.diffs:
        raise ExportIncomplete("The review package has no Diffs.")
    for diff in package.diffs:
        if not diff.changed_files:
            raise ExportIncomplete(
                f"The {diff.platform.value} {diff.category.value} Diff "
                "has no Changed Files."
            )
    if package.missing:
        paths = ", ".join(m.path for m in package.missing)
        raise ExportIncomplete(f"These Changed Files have no Revision: {paths}.")
    # B1 and B3 need these; a "Materials assembled" package has both.
    if not package.svn_branch:
        raise ExportIncomplete("The review package has no SVN Branch.")
    if not any(
        b.build_number == package.preselected_build for b in package.jenkins_builds
    ):
        raise ExportIncomplete("The review package has no preselected Jenkins Build.")


def _diff_order(diff: Diff) -> tuple[int, int]:
    """Sort Diffs by the defined Platform and Category order."""
    return list(Platform).index(diff.platform), list(Category).index(diff.category)


class ExportService:
    """Validate and render review artifacts and publish them in one SVN commit."""

    def __init__(
        self,
        repository: ReviewPackageRepository,
        templates: TemplateStore,
        svn: SvnAdapter,
        prefix: str,
    ) -> None:
        """Connect export to the stored package, templates, SVN adapter, and filename
        prefix.
        """
        self._repository = repository
        self._templates = templates
        self._svn = svn
        self._prefix = prefix

    def export(self, review_id: str) -> ExportResult:
        """Publish the Review Checklist, Review Record, and Diffs in one SVN commit.

        Args:
            review_id: ID of a Review Package in Materials assembled status.

        Returns:
            The destination and artifact names with the Revision confirmed by SVN.

        Raises:
            AppError: The package cannot be exported or artifact generation failed.
            IntegrationUnavailable: SVN did not confirm the operation.
            IntegrationRefused: SVN explicitly refused the commit.
        """
        try:
            with _export_lock:
                result = self._export(review_id)
        except IntegrationUnavailable as exc:
            _log(review_id, "unavailable", f"{exc.source.upper()}_UNAVAILABLE")
            raise
        except IntegrationRefused as exc:
            _log(review_id, "refused", f"{exc.source.upper()}_COMMIT_FAILED")
            raise
        except AppError as exc:
            _log(review_id, "refused", exc.code)
            raise
        _log(review_id, "exported", None, result)
        return result

    def _export(self, review_id: str) -> ExportResult:
        """Check eligibility, render both documents, and commit the documents and Diffs
        together.
        """
        # Step 2: eligibility (2a).
        package = self._repository.get(review_id)
        if package is None:
            raise ReviewPackageNotFound()
        if package.status != ReviewPackageStatus.MATERIALS_ASSEMBLED:
            raise ReviewPackageNotExportable(package.status)
        # Steps 2-3: both templates (2b), the required data (3a), both documents (3b).
        files = self.generate(package)
        # Steps 4-5.
        return self.commit(
            package, files, f"Export review {review_id} for {package.jira_ticket_key}"
        )

    def generate(
        self, package: ReviewPackage, closure: ClosureContent | None = None
    ) -> dict[str, bytes]:
        """Open both templates (2b), check the required data (3a), and fill both
        documents (3b), with no SVN call. With ``closure``, the documents also hold
        what closure captured (design/cls.md, Closure fields).

        Returns:
            The files in commit order: checklist, record, then Diffs in
            Platform-then-Category order.
        """
        workbook = self._templates.checklist()
        document = self._templates.record()

        _check_complete(package)
        ticket = package.jira_ticket_key
        folder_link = self._svn.repository_link(f"{EXPORT_ROOT}/{ticket}")
        checklist = checklist_name(ticket)
        # The stored SVN-generated text, unchanged (BR-svn-diff-required).
        diffs = {
            diff_name(ticket, diff): diff.diff.encode("utf-8")
            for diff in sorted(package.diffs, key=_diff_order)
        }
        try:
            files = {
                checklist: ChecklistWriter(self._svn.repository_link).write(
                    package, workbook, closure
                ),
                record_name(self._prefix, ticket): RecordWriter().write(
                    package, document, checklist, folder_link, list(diffs), closure
                ),
            }
        except AppError:
            raise  # a label the template lacks is 2b, already named
        except Exception:  # noqa: BLE001 - any writer failure is 3b (design/cls.md)
            raise ExportGenerationFailed() from None
        return files | diffs

    def commit(
        self,
        package: ReviewPackage,
        files: dict[str, bytes],
        message: str,
        remove_stale: bool = False,
        before: Callable[[], None] | None = None,
        after: Callable[["ExportResult"], None] | None = None,
    ) -> ExportResult:
        """Step 4: one commit of ``files`` to ``reviews/<ticket>``, one at a time per
        Application; success only once SVN confirms it (4a2).

        Args:
            package: The Review Package whose folder receives the files.
            files: The generated files, in commit order.
            message: The SVN commit message.
            remove_stale: Also delete, in the same commit, each listed file that is
                one of this Jira Ticket's nine Diff names and is not being written
                (closure only; design/cls.md, Files and names).
            before: Run first inside the lock; raising stops the commit.
            after: Run with the result inside the same lock hold, so a second
                caller's ``before`` sees what it did (closure's "Closed").

        Raises:
            IntegrationUnavailable: SVN did not confirm the operation.
            IntegrationRefused: SVN explicitly refused the commit.
        """
        ticket = package.jira_ticket_key
        folder = f"{EXPORT_ROOT}/{ticket}"
        with _export_lock:
            if before is not None:
                before()
            remove: list[str] = []
            if remove_stale:
                stale = known_diff_names(ticket) - set(files)
                remove = [n for n in self._svn.list_files(folder) if n in stale]
            if remove:
                revision = self._svn.commit_files(folder, files, message, remove)
            else:
                revision = self._svn.commit_files(folder, files, message)
            # Step 5.
            result = ExportResult(
                folder, self._svn.repository_link(folder), revision, list(files)
            )
            if after is not None:
                after(result)
        return result

    def read_file(self, review_id: str, name: str, revision: int) -> bytes:
        """Read a committed review artifact from the package's SVN folder.

        Args:
            review_id: ID of the Review Package that owns the artifact.
            name: Exact filename allowed by the package's export.
            revision: SVN Revision at which to read the file.

        Returns:
            The committed artifact's bytes.

        Raises:
            ReviewPackageNotFound: The Review Package is absent.
            ExportFileNotFound: The filename is outside the package's export or
                the file is absent at the requested Revision.
            IntegrationUnavailable: SVN could not serve the read.
        """
        try:
            content = self._read_file(review_id, name, revision)
        except IntegrationUnavailable as exc:
            _log_download(
                review_id, name, revision, f"{exc.source.upper()}_UNAVAILABLE"
            )
            raise
        except AppError as exc:
            _log_download(review_id, name, revision, exc.code)
            raise
        _log_download(review_id, name, revision, None)
        return content

    def _read_file(self, review_id: str, name: str, revision: int) -> bytes:
        """Validate an artifact name and retrieve its committed contents through the SVN
        adapter.
        """
        package = self._repository.get(review_id)
        if package is None:
            raise ReviewPackageNotFound()
        if name not in self._export_names(package):
            raise ExportFileNotFound()
        path = f"{EXPORT_ROOT}/{package.jira_ticket_key}/{name}"
        content = self._svn.read_file(path, revision)
        if content is None:
            raise ExportFileNotFound()
        return content

    def _export_names(self, package: ReviewPackage) -> set[str]:
        """The file names this package's export produces, with the export's naming;
        none for a Jira Ticket key that cannot name one folder."""
        ticket = package.jira_ticket_key
        if _ticket_key_problem(ticket):
            return set()
        return {
            checklist_name(ticket),
            record_name(self._prefix, ticket),
            *(diff_name(ticket, diff) for diff in package.diffs),
        }


def _log(
    review_id: str, outcome: str, code: str | None, result: ExportResult | None = None
) -> None:
    """One line per export; never file contents, diff text, template paths, or
    credentials (section 8.2.7)."""
    logger.info(
        "export review_id=%r outcome=%s code=%s folder=%s revision=%s",
        review_id,
        outcome,
        code,
        result.folder if result else None,
        result.revision if result else None,
    )


def _log_download(review_id: str, name: str, revision: int, code: str | None) -> None:
    """One line per download; never the file's content (section 8.2.7)."""
    logger.info(
        "download review_id=%r name=%r revision=%s outcome=%s code=%s",
        review_id,
        name,
        revision,
        "downloaded" if code is None else "refused",
        code,
    )
