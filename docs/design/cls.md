# Review Closure Design

**Project:** RevView/OMNI
**Team:** Team 8
**Area:** `UC-CLS`

> **Realizes:** [`UC-CLS-export-review-artifacts`](../requirements/use-cases.md#uc-cls-export-review-artifacts-export-review-artifacts-to-svn) (main success scenario; extensions 2a, 2b, 3a, 3b, 4a; POST-1 and POST-2; step 5's opening of each committed file, amended 2026-12-05), and with it `FR-EXPORT-legacy-format` ([specification](../requirements/software-requirements-specification.md#52-non-use-case-functional-requirements), [build-context issue #48](https://github.com/olehzu/RevView-OMNI/issues/48)). **Not in the v1.0.0 slice:** POST-3 and the use case's closing line on auditing unsuccessful attempts, by the team's scope decision of 2026-12-01 that moved `FR-AUDIT-action-log` to the Spring release (see Open questions & risks).
> **Also realizes (Spring):** [`UC-CLS-close-review`](../requirements/use-cases.md#uc-cls-close-review-close-a-review-and-retain-evidence) (main success scenario; extensions 2a, 3a, 4a; POST-1 and POST-2), and the closure part of `FR-AUDIT-action-log`. The use case cites no `FR-*` of its own.
> **Depends on:** `BR-review-package-exportable`, `BR-diff-checklist-match`, `BR-review-nine-parts`, `BR-svn-diff-required`, `BR-author-owns-change-rationale` ([business rules](../requirements/business-rules.md)); `CO-export-format-preserved`, `CO-public-repository`, `CO-sandbox-development`, `SEC-no-production-credentials-in-development`, `SEC-authenticated-access`, `SEC-role-based-review-access`, `SI-svn-write` ([specification](../requirements/software-requirements-specification.md)); [architecture-of-record](architectural-design.md) sections 5.2 (Export, Integration Gateway), 8.1, and 8.2.1–8.2.8 and 8.2.10; the stored Review Package of [design/rev.md](rev.md)
> **Closure also depends on:** `BR-review-package-required`, `BR-reviewer-assessment-based-on-checklist`, `BR-review-record-fields`; `FR-AUDIT-action-log`; architecture sections 8.2.9; the Review Sections, Section Assessments, findings (Review Comments), `ChecklistCriteria`, and "Notified" status of [design/ass.md](ass.md)
> **See:** [use cases](../requirements/use-cases.md), [specification](../requirements/software-requirements-specification.md), [architecture-of-record](architectural-design.md), [glossary](../requirements/project-glossary.md), [open issues](../requirements/OPEN-ISSUES.md)
> **Designed against:** export: `f065e8d` (`main`, merged PR #66), built in PR #70. Download amendment (2026-12-05): `eff2b2c` (PR #70's branch, since merged). Closure: `8e66f63` (`main`, merged PR #70), plus design/ass.md from open [PR #72](https://github.com/olehzu/RevView-OMNI/pull/72).
> **Closure build order:** PR #72 (ass.md) → the `ASS` build, which adds the "Notified" value and seeds a package in it → `SEC-authenticated-access` for real roles → closure. `UC-NOT-notify-reviewers` is not needed first. Release: `Spring` ([traceability](../traceability.md)).

---

_**How to use this template.** Copy it to `docs/design/<area>.md`, named for the lowercase area code (`ord.md` for `UC-ORD-*`). Instructions appear in italic square brackets; leave them in place until the document is stable, because the agent reads them on every later pass. The full worked example is Project Pulse's [`not.md`](https://github.com/Washingtonwei/project-pulse/blob/main/docs/design/not.md); read it for the shape, not for the answers._

_**What this document is.** The **design-of-record** for one use case area: how the code will realize its use cases, written **before** the code and approved before anyone builds from it. It is the last document your agent reads before it writes code, so anything it leaves out, the agent invents._

_**What it is not.** A copy of your use cases. It **cites** `UC-*`, `FR-*`, and `BR-*` by identifier and never restates what the system shall do; it says only how._

_**One document per area, not per use case.** The overview, the class diagram, and the data model are **revised in place**. The sequence diagrams, the API contract rows, and the test rows are **appended**, one set per use case. Never add a `## UC-…` section that repeats the whole skeleton._

_**How much to write.** Pin down what a wrong guess would break: a requirement, a business rule, a quality attribute, or the contract between two parts of your team. Leave the rest for the agent to derive while it builds._

---

## Overview

_[One paragraph: what this area does, which components of the architecture-of-record it lives in, and what it reads from or calls in other areas.]_

Export turns a stored Review Package into the client's Review Checklist (Excel) and Review Record (Word) and commits them, with the package's Diffs, in **one** SVN commit to `reviews/<ticket>/`. It is the cross-cutting **Export** component of [architecture section 5.2](architectural-design.md#52-use-case-areas-and-components), invoked from the `CLS` area. It reads the Review Package that Review Preparation stored ([design/rev.md](rev.md)) and reaches SVN only through the Integration Gateway's SVN adapter (section 8.2.4). It stores nothing of its own: the SVN commit is the durable result.

After a confirmed export, the Author can download each committed file. The file is read back from SVN at the export's Revision through the same adapter, so what the Author opens is exactly what was committed. This matters wherever the SVN location is not reachable from the browser, as on the deployed demo, where SVN is a `file://` repository inside the server (amended 2026-12-05).

**v1.0.0 boundary.**

- **Who:** the package's Author only (`OI-48`, provisional). Enforced when `SEC-authenticated-access` lands; until then the slice runs on a developer's machine with the one synthetic Author, as in rev.md.
- **When:** only a package in "Materials assembled" (`OI-40`, provisional; see Key decisions).
- **Templates:** the client's templates are confidential and never enter the repository (`CO-public-repository`). The Application loads both from paths in its settings. For development and the sandbox, a script writes synthetic look-alike templates to a local folder outside the repository.
- **Repeat export:** replaces the same-named files in a new SVN commit (`OI-64`, provisional).
- **Audit:** not in this slice (POST-3). The export logs its outcome (section 8.2.7); that log line is not an Audit Event.

**Closure (Spring).** Review Closure is the `CLS` area's Review Closure component (section 5.2). It runs on a "Notified" Review Package whose Review Sections are all resolved ([design/ass.md](ass.md)). It does three things in order:

1. It captures the closer's final review outcome and freezes the review as **"Closure pending"**.
2. It commits the filled Review Checklist, Review Record, and Diffs to `reviews/<ticket>/` in one SVN commit, reusing Export's generation and commit. The documents now include the Reviewers' answers, the final outcome, and every finding with its status.
3. When SVN confirms the commit, it marks the review **"Closed"**.

**That SVN commit is the retained evidence package and final record (POST-2).** The in-memory store is only a working copy, because a restart loses it. Closure reads assessments and findings through ass.md's repository methods and calls no external system except that one SVN commit.

- **Who:** the package's Author or the Moderator (the use case's actor; `OI-15`). Until `SEC-authenticated-access` lands, the closer is the server-configured synthetic Author, as for export.
- **When:** only from "Notified", or from "Closure pending" to retry.
- **Plain export stays "Materials assembled" only,** so it can never replace a closed review's documents with ones whose Reviewer columns are blank.

## Components & classes

_[One class diagram for the whole area, and one line per class or file saying what it does and whether it is **new** or **reused**. If the repository has no code for this area yet, list the files you expect the agent to create and mark them all new.]_

```mermaid
classDiagram
    direction LR
    class ExportRouter {
        <<new>>
        +export(reviewId) Response
        +download(reviewId, name, revision) Response
    }
    class ExportService {
        <<reused, extended>>
        +export(reviewId) ExportResult
        +generate(package, closure?) GeneratedFiles
        +commit(package, files, message, removeStale) ExportResult
        +read_file(reviewId, name, revision) bytes
    }
    class ClosureRouter {
        <<new>>
        +close(reviewId, request) Response
        +get(reviewId) Response
    }
    class ClosureService {
        <<new>>
        +close(reviewId, closer, request) ClosureRecord
        +get(reviewId) ClosureRecord
    }
    class ClosureRecord { <<new>> }
    class ChecklistCriteria {
        <<reused, from ass.md>>
        +items(platform) List~str~
    }
    class ExportSettings {
        <<new>>
        +from_environment() ExportSettings
    }
    class TemplateStore {
        <<new>>
        +checklist() Workbook
        +record() Document
    }
    class ChecklistWriter {
        <<new>>
        +write(package, workbook) bytes
    }
    class RecordWriter {
        <<new>>
        +write(package, document, names) bytes
    }
    class ReviewPackageRepository {
        <<reused, extended>>
        +get(reviewId) ReviewPackage
        +assessments(reviewId) List~SectionAssessment~
        +comments(reviewId) List~ReviewComment~
        +begin_closure(reviewId, check, record, event) ClosureRecord
        +finish_closure(reviewId, record, event)
        +closure(reviewId) ClosureRecord
    }
    class SvnAdapter {
        <<reused, extended, interface>>
        +find_branches(ticketKey) List~str~
        +changed_files(branch) List~SvnChangedFile~
        +repository_link(path) str
        +list_files(folder) List~str~
        +commit_files(folder, files, message, remove) str
        +read_file(path, revision) bytes
    }
    class FakeSvnAdapter { <<reused, extended>> }
    class CliSvnAdapter { <<reused, extended>> }
    class IntegrationRefused { <<new>> }
    ExportRouter --> ExportService
    ExportService --> ReviewPackageRepository
    ExportService --> TemplateStore
    ExportService --> ChecklistWriter
    ExportService --> RecordWriter
    ExportService --> SvnAdapter
    TemplateStore --> ExportSettings
    ClosureRouter --> ClosureService
    ClosureService --> ReviewPackageRepository
    ClosureService --> ExportService
    ClosureService --> ClosureRecord
    ChecklistWriter --> ChecklistCriteria
    SvnAdapter <|.. FakeSvnAdapter
    SvnAdapter <|.. CliSvnAdapter
    CliSvnAdapter ..> IntegrationRefused : raises
```

Backend, under `backend/`:

- `app/cls/export.py` (new): `ExportService`. Checks eligibility (2a), loads the templates (2b), checks the required data (3a), fills both documents and names the Diff files (3), commits them (4), and returns the result (5). Logs one line per export: review id, Jira Ticket key, folder, outcome code, and Revision on success. It never logs file contents, diff text, template paths, or credentials (section 8.2.7).
- `app/cls/errors.py` (new): the export's error codes, shared by the service, the template store, and the writers (added during the build).
- `app/cls/checklist.py` (new): `ChecklistWriter`, which fills the Review Checklist per the Field mapping below.
- `app/cls/record.py` (new): `RecordWriter`, which fills the Review Record per the Field mapping below.
- `app/cls/templates.py` (new): `TemplateStore`, which opens the two templates from their configured paths for each export. A missing path, missing file, or unreadable file raises the 2b error naming which template.
- `app/cls/settings.py` (new): `ExportSettings`, read once at startup (section 8.2.6): `REVVIEW_CHECKLIST_TEMPLATE` and `REVVIEW_RECORD_TEMPLATE` (paths) and `REVVIEW_EXPORT_PREFIX` (default the stand-in `SYNCO-PRD100`). An empty template path is allowed at startup and becomes 2b at export time, so the rest of the Application still runs.
- `app/cls/router.py` (new): the endpoint below; registered in `app/main.py` (reused, extended).
- `app/integration/svn.py` (reused, extended): `repository_link(path)` on `SvnAdapter`, a pure function with no SVN call that builds a repository link from the adapter's link base, the same way Changed File links are built; it gives B1 and `folder_link` before the commit. And `commit_files(folder, files, message)`, returning the new Revision as a string. Every file is put in `folder` in one commit, creating the folder if missing and replacing existing files. `FakeSvnAdapter` records each commit so tests can inspect it, and can be told to fail or refuse.
- `app/integration/svn_cli.py` (reused, extended): `CliSvnAdapter.commit_files` runs `svnmucc` once with the adapter's existing settings and credential handling (password on stdin, never on the command line or in logs).
- `app/integration/common.py` (reused, extended): `IntegrationRefused(source)`, raised when the system answered but refused the write (authorization or a lock). `IntegrationUnavailable` keeps meaning "did not answer".
- `app/errors.py` (reused, extended): `IntegrationRefused` becomes `502 <SOURCE>_COMMIT_FAILED` with `source` set, next to the existing `IntegrationUnavailable` handler.
- `app/rev/models.py` and `app/rev/repository.py` (reused, read only).
- **Closure (Spring):**
  - `app/cls/closure.py` (new): `ClosureService`. It checks closability and the sections (2a) and the outcome against the findings (3a). It then captures the outcome and moves the review to "Closure pending" (step 3), generates and commits through `ExportService` (step 4), and marks the review "Closed" (step 5). It logs one line per attempt (section 8.2.7).
  - `app/cls/closure_models.py` (new): `ClosureRecord`, `FinalStatus` (`pass`, `fail`, `closed-with-findings`), `FindingSummary`, and the request and response models.
  - `app/cls/router.py` (reused, extended): the two closure routes below.
  - `app/cls/errors.py` (reused, extended): the closure codes.
  - `app/cls/export.py` (reused, extended): the generation and the commit are split out of `export` into `generate(package, closure=None)` and `commit(...)`, which closure calls. The commit message, lock, and logging stay as they are. `export` keeps its own eligibility check.
  - `app/cls/checklist.py` and `app/cls/record.py` (reused, extended): when a closure is given, they also fill the Closure fields in the Field mapping. Without one, the output is unchanged.
  - `app/rev/models.py` (reused, extended): `ReviewPackageStatus` gains "Closure pending" and "Closed".
  - `app/rev/repository.py` (reused, extended): closure storage and the two transitions, each inserted with its Audit Event under the existing lock (see Implementation rules).
  - `app/integration/svn.py` and `app/integration/svn_cli.py` (reused, extended): `list_files(folder)`, a read-only listing of the file names directly in `folder` (empty when the folder does not exist), runs `svn list`. `commit_files` gains `remove`, a list of file names in `folder` that are deleted in the same `svnmucc` call as the puts. `FakeSvnAdapter` keeps the folder contents so that listing and removal can be tested.
  - From ass.md (reused): `ChecklistCriteria` (`app/ass/criteria.py`), the Section Assessment and Review Comment models, the section-state rules, and the synthetic identity module.
- Tests: `tests/test_cls_export.py` (new); `tests/test_cls_closure.py` (new, for closure; also the store's transitions and the commit's stale-Diff removal); `tests/test_identity.py` (extended: closure's `401` and foreign-package `403`); `tests/test_svn_cli_commit.py` (new; the CLI commit's outcome with `svnmucc` replaced, so it runs where Subversion is not installed); `tests/test_svn_cli_sandbox.py` (extended for the commit).

Added by the download amendment (2026-12-05):

- `app/integration/svn.py` (extended): `read_file(path, revision)` returns the file's bytes at that Revision, `None` when SVN reports that the path does not exist there, and raises `IntegrationUnavailable("SVN")` for anything else. `FakeSvnAdapter` answers from its recorded `commits` and can be told to fail.
- `app/integration/svn_cli.py` (extended): `CliSvnAdapter.read_file` runs `svn cat -r <N> <url>@<N>` with the existing settings and credential handling, reading the output as **bytes**. The existing runner decodes output as UTF-8 text, which would corrupt `.xlsx` and `.docx` files, so `read_file` gets a second runner: the same command flags (`--non-interactive`, `--no-auth-cache`), timeout, and credential handling, with the password sent on stdin as UTF-8 bytes and never on the command line (section 8.2.6). Only stderr is decoded, with undecodable bytes replaced, to match error codes; stdout is returned untouched (POST-1). "Not found", for `read_file` only, is `E160013`, `W160013`, `E200009`, and `E160006` ("No such revision", a Revision above the head), so a bad Revision is not reported as an outage (section 8.2.1). (Changed during the build: the design first reused the existing `_NOT_FOUND` codes, but their `E170000` from `svn cat` means an unusable repository URL, a configuration fault that must read as unavailable.) The sandbox contract test pins the codes it observes, as for the commit.
- `app/cls/export.py` (extended): `ExportService.read_file(reviewId, name, revision)` first checks the package's Jira Ticket key with the export's own key check (`_ticket_key_problem`); a key that fails it has no allowed names, so the answer is `404 EXPORT_FILE_NOT_FOUND` with no SVN call, and the read never leaves `reviews/` (`SI-svn-write`). It then builds the package's export file names with the same naming the export uses. It refuses any other name, then reads `reviews/<ticket>/<name>` at the Revision. It logs one line per download: review id, file name, Revision, and outcome code, never the content (section 8.2.7).
- `app/cls/router.py` (extended): the download route below. It returns the file itself, not the envelope. The name is declared as a path parameter (`{name:path}`), so a name holding `/` or `..` still reaches the service's allowlist and gets `EXPORT_FILE_NOT_FOUND`, not the router's generic `404 NOT_FOUND`.
- Frontend `src/cls/exportArtifacts.ts` (extended): `downloadFile(reviewId, name, revision, fetch?)` fetches the file. On success it returns the file as a Blob. On failure it reads the error envelope with the trunk's `parseEnvelope` and returns the `ApiError`; a rejected fetch gives `API_UNREACHABLE`. Download errors use their own message map, `downloadMessage`, which extends the export's messages, overrides `SVN_UNAVAILABLE`, and adds `EXPORT_FILE_NOT_FOUND` (Error messages table), so a failed download never says "nothing was exported" after a confirmed export.
- Tests: `tests/test_svn_cli_read.py` (new, added during the build): the CLI read's outcome with `svn` replaced, so it runs where Subversion is not installed, including the password on stdin, which the `file://` sandbox cannot check. The sandbox contract test covers the committed bytes and the not-found cases.
- Frontend `src/cls/ExportPanel.tsx` (extended): each file name in the export result becomes a control that calls `downloadFile` with the result's Revision. The control saves the Blob under the file's name through a temporary object URL. On failure it shows the message under the file list.

Sandbox, under `sandbox/`:

- `templates/create_templates.py` and `templates/README.md` (new): write synthetic look-alike templates to a folder outside the repository and print the two paths to set. They have the client's structure: the same tabs (a field-and-check overview tab and `Review Data - <Platform>` tabs), the A1–A3 labels, two-row headers merged per column, the `Compliance Check` group over ten named checks in H5:Q6, the Y/N/N/A dropdown on H7:Q500, header formatting, column widths, and frozen panes; and the Review Record's title and its summary, dates, participants, review-materials, and findings sections, holding the three labels the Field mapping looks up. All text is the team's own wording, and every name is a stand-in. Reason: a bare template does not show what the export produces, or whether filling keeps the template's merges, validation, and formatting. Safeguard (`CO-public-repository`): the wording is written by the team and confirmed line by line by Oleh Zubariev, who has seen the client's templates, before the pull request merges; the list to confirm is in that pull request. Synthetic Data only (`CO-sandbox-development`). (Changed after this design merged, during the build: it replaces bare templates with `Check 1` to `Check 10` and no help sheets.)

Frontend, under `frontend/`:

- `src/cls/exportArtifacts.ts` (new): `exportArtifacts(reviewId)` through the trunk's `request`; `canExport(pkg)`; the area's error messages for `messageFor`.
- `src/cls/ExportPanel.tsx` (new): the **Export to SVN** button, enabled only when `canExport` is true (a convenience; section 8.2.5), and the result: SVN folder link, Revision, and file names.
- `src/rev/ReviewPackagePage.tsx` (reused, extended): renders `ExportPanel` below the Assemble controls, passing an `onReload` callback that the panel calls after `REVIEW_PACKAGE_NOT_EXPORTABLE`.
- Tests: `src/cls/exportArtifacts.test.ts` (new).
- **Closure (Spring):**
  - `src/cls/closeReview.ts` (new): `closeReview(reviewId, request)` and `getClosure(reviewId)` through the trunk's `request`; `canClose(pkg)`; and the area's closure error messages for `messageFor`.
  - `src/cls/ClosurePanel.tsx` (new), rendered by `ReviewPackagePage` when the package is "Notified", "Closure pending", or "Closed".
    - While "Notified", it shows a **Close review** form with a choice of final status and a disposition field. The panel reads the section list and findings from ass.md's routes and shows the disposition field when any finding is open or disputed. It also lists the sections that still block closure, as a convenience (section 8.2.5). It sends `seen` from the same section list and findings it shows.
    - While "Closure pending", it shows the captured outcome and a **Retry closing** button that sends no body.
    - Once "Closed", it is the closure view (specification section 8.1): the final status, disposition, closer, date closed in Central Time, every finding with its status, and the SVN folder link, Revision, and files.
    - Each file in the closure view downloads exactly as in the export result, at the closure's Revision: the route only allows the package's export file names, and closure commits under those names. The file list and its download control are one shared component, `src/cls/DownloadList.tsx`, used by both panels (added 2026-12-06, after the deployed demo showed the closed files could not otherwise be opened).
  - Tests: `src/cls/closeReview.test.ts` (new).

**Dependencies,** confirmed by Oleh Zubariev on 2026-12-04 as the charter requires: `openpyxl` (Excel), `python-docx` (Word), and `svnmucc`; and `tzdata`, Windows only (`sys_platform == "win32"`), so `ZoneInfo("America/Chicago")` works where the system has no time zone database (confirmed by Oleh Zubariev, added during the build). `svnmucc` ships with the Subversion command-line client the SVN adapter already needs. `/implement` pins exact versions in `backend/pyproject.toml`. Nothing else is added.

## Sequence

_[One sequence diagram per use case for its main success scenario. **Label each interaction with the use case step it implements.** Use `alt` blocks for extensions.]_

### UC-CLS-export-review-artifacts: exporting to SVN

```mermaid
sequenceDiagram
    actor A as Author
    participant P as ReviewPackagePage / ExportPanel
    participant API as ExportRouter
    participant S as ExportService
    participant R as ReviewPackageRepository
    participant T as TemplateStore
    participant G as SvnAdapter (Integration Gateway)
    A->>P: Export on an open package (step 1)
    P->>API: POST /api/v1/review-packages/{id}/export (step 1)
    API->>S: export(id)
    S->>R: get(id) (step 2)
    alt unknown id
        S-->>P: 404 REVIEW_PACKAGE_NOT_FOUND
    else not "Materials assembled", or not the Author once sign-in lands (2a)
        S-->>P: 409 REVIEW_PACKAGE_NOT_EXPORTABLE / 403
    end
    S->>T: open both templates (step 2)
    alt a template is missing or unreadable (2b)
        S-->>P: 503 EXPORT_TEMPLATE_UNAVAILABLE naming which; nothing committed
    end
    S->>S: check ticket key, Changed Files, and Diffs (step 3)
    alt something required is missing (3a)
        S-->>P: 409 EXPORT_INCOMPLETE naming what; nothing committed
    end
    S->>S: fill checklist and record, name the Diff files (step 3)
    alt generation fails (3b)
        S-->>P: 500 EXPORT_GENERATION_FAILED; nothing committed
    end
    S->>G: commit_files("reviews/<ticket>", files, message) (step 4)
    alt SVN did not answer (4a)
        G-->>S: IntegrationUnavailable("SVN")
        S-->>P: 503 SVN_UNAVAILABLE, source "SVN"
    else SVN refused the commit (4a)
        G-->>S: IntegrationRefused("SVN")
        S-->>P: 502 SVN_COMMIT_FAILED, source "SVN"
    else SVN confirmed the commit (4a2)
        G-->>S: Revision
        S-->>API: folder, folder link, Revision, files (step 5)
        API-->>P: 200
        P->>A: show the SVN location, Revision, and files (step 5)
    end
```

The checks run in the use case's order, so a request that fails several of them reports the first. No interaction is unlabelled except the router's hand-off and the log line of section 8.2.7.

### UC-CLS-export-review-artifacts: opening an exported file (step 5)

```mermaid
sequenceDiagram
    actor A as Author
    participant P as ExportPanel
    participant API as ExportRouter
    participant S as ExportService
    participant R as ReviewPackageRepository
    participant G as SvnAdapter (Integration Gateway)
    A->>P: choose a file in the export result (step 5)
    P->>API: GET /api/v1/review-packages/{id}/export/files/{name}?revision=N (step 5)
    API->>S: read_file(id, name, N)
    S->>R: get(id)
    alt unknown id
        S-->>P: 404 REVIEW_PACKAGE_NOT_FOUND
    else name is not one of this package's export files
        S-->>P: 404 EXPORT_FILE_NOT_FOUND
    end
    S->>G: read_file("reviews/<ticket>/<name>", N) (step 5)
    alt SVN did not answer
        G-->>S: IntegrationUnavailable("SVN")
        S-->>P: 503 SVN_UNAVAILABLE, source "SVN"
    else not in SVN at that Revision
        G-->>S: None
        S-->>P: 404 EXPORT_FILE_NOT_FOUND
    else found
        G-->>S: file bytes
        S-->>P: 200, the file as an attachment
        P->>A: the browser saves the file (step 5)
    end
```

### UC-CLS-close-review: closing a review and retaining its evidence

```mermaid
sequenceDiagram
    actor C as Author or Moderator
    participant P as ReviewPackagePage / ClosurePanel
    participant API as ClosureRouter
    participant S as ClosureService
    participant R as ReviewPackageRepository
    participant E as ExportService
    participant G as SvnAdapter (Integration Gateway)
    C->>P: choose final status, disposition if needed, Close review (step 1)
    P->>API: POST /api/v1/review-packages/{id}/closure (step 1)
    API->>S: close(id, closer, request) (step 1)
    S->>S: read each section's Checklist Items, before the lock (step 2)
    alt template unreadable
        S-->>P: 503 REVIEW_TEMPLATE_UNAVAILABLE; review stays "Notified"
    end
    S->>R: begin_closure(id, checks, record, Audit Event), under the lock (steps 2-3)
    alt export data checks fail, or seen differs from the stored state (8.2.8)
        R-->>P: 409 EXPORT_INCOMPLETE or 409 CLOSURE_STALE; review stays "Notified"
    end
    alt unknown id
        R-->>P: 404 REVIEW_PACKAGE_NOT_FOUND
    else not "Notified" and not "Closure pending"
        R-->>P: 409 REVIEW_NOT_CLOSABLE naming the status
    else "Closure pending" and the request names a different outcome (4a2)
        R-->>P: 409 CLOSURE_OUTCOME_FIXED; nothing changed
    else "Notified", a section unassessed, in progress, deferred, or assessed by several Reviewers (2a)
        R-->>P: 409 CLOSURE_SECTIONS_INCOMPLETE naming each section; nothing changed (2a1)
    else "Notified", unresolved findings and final status pass or no disposition (3a)
        R-->>P: 422 CLOSURE_INVALID; nothing changed
    else "Notified" and the checks pass
        R->>R: save ClosureRecord with outcome and findings summary, status "Closure pending", Audit Event (step 3, 3a1)
    end
    S->>E: generate(package, closure) (step 4)
    S->>G: list_files("reviews/<ticket>") (step 4)
    S->>G: commit_files(folder, files, message, remove stale Diffs) (step 4)
    alt template, generation, or SVN failure (4a)
        G-->>S: IntegrationUnavailable / IntegrationRefused, or a 2b/3b error
        S-->>P: the export's code; status stays "Closure pending" (4a1)
        C->>P: Retry closing once the cause is fixed (4a2)
    else SVN confirmed the commit
        G-->>S: Revision
        S->>R: finish_closure(id, folder, Revision, closed_at, Audit Event): status "Closed" (step 5)
        S-->>P: 200, the ClosureRecord (step 5)
        P->>C: show the closure view (step 5)
    end
```

Step 2's checks and step 3's save happen in one repository lock hold, so no Section Assessment or finding can be saved between the check and the freeze. A retry from "Closure pending" skips steps 2–3 and repeats only steps 4–5 from the stored ClosureRecord. 2a2's "resolves the issue" happens in `UC-ASS-assess-review-section`, not here. Every interaction names a step except the router's hand-off and the log line of section 8.2.7.

## API contract

_[One row per endpoint. **This section is never dropped.** Use the error shape section 8.2 fixes.]_

The Caller column describes permissions when `SEC-authenticated-access` lands. Until then the route runs on a developer's machine with Synthetic Data. All responses use the section 8.2.3 envelope: `{"data": …}` or `{"error": {"code", "message", "source"}}`.

| Endpoint or job | Caller (who may) | Request | Success | Errors, by extension |
|---|---|---|---|---|
| `POST /api/v1/review-packages/{reviewId}/export` | The package's authenticated Author (`OI-48`, provisional) | None | `200`, only after SVN confirms the commit (4a2): `folder` (`reviews/<ticket>`), `folder_link` (the folder's repository link), `revision` (the commit's Revision), `files` (file names in commit order: checklist, record, then Diffs in Platform-then-Category order) | Unknown id: `404 REVIEW_PACKAGE_NOT_FOUND`. 2a, status not "Materials assembled": `409 REVIEW_PACKAGE_NOT_EXPORTABLE`, message naming the status. 2a, not the Author, once sign-in lands: `403`; unauthenticated `401`. 2b: `503 EXPORT_TEMPLATE_UNAVAILABLE`, `source: null`, message naming the Review Checklist or Review Record template. 3a: `409 EXPORT_INCOMPLETE`, message naming the gap. 3b: `500 EXPORT_GENERATION_FAILED`. 4a, SVN did not answer: `503 SVN_UNAVAILABLE`, `source: "SVN"`. 4a, SVN refused: `502 SVN_COMMIT_FAILED`, `source: "SVN"`. No error leaves a partial commit, because the commit is one atomic operation |
| `GET /api/v1/review-packages/{reviewId}/export/files/{name}?revision=<N>` (step 5; amended 2026-12-05) | Same as export: whatever sign-in protects `/api/v1`, and the per-Author check when `OI-48` is enforced | `name`: one of the file names this package's export produces (checklist, record, or a Diff), URL-encoded. `revision`: a positive integer up to 2147483647, the `revision` from the export's `200` (the upper bound, added during the build, is svn's revision range where `long` is 32-bit; above it svn may report a syntax error, which would read as an outage) | `200` with the file itself, not the envelope (section 8.2.3, as amended). `Content-Type` by extension: `.xlsx` and `.docx` their Office types, `.diff` `text/plain; charset=utf-8`. `Content-Disposition: attachment` with the file name, in the RFC 5987 form as well, because the checklist name has spaces | Unknown id: `404 REVIEW_PACKAGE_NOT_FOUND`. Name not one of this package's export files, or not in SVN at that Revision: `404 EXPORT_FILE_NOT_FOUND`. `revision` missing or not a positive integer: `422 VALIDATION_FAILED`. SVN did not answer: `503 SVN_UNAVAILABLE`, `source: "SVN"`. Errors keep the envelope |
| `POST /api/v1/review-packages/{reviewId}/closure` (Spring) | The package's authenticated Author or the Moderator (the use case's primary actor; `OI-15`) | From "Notified": `final_status` (`pass`, `fail`, or `closed-with-findings`), `disposition` (text, required when any finding is unresolved), and `seen` (the findings and assessments the closer's page showed; see Closure checks). From "Closure pending": no body | `200`, only after SVN confirms the commit: the ClosureRecord (below), with status "Closed" | Unknown id: `404 REVIEW_PACKAGE_NOT_FOUND`. Any status other than "Notified" or "Closure pending", including "Closed": `409 REVIEW_NOT_CLOSABLE`, naming the status. 2a: `409 CLOSURE_SECTIONS_INCOMPLETE`, naming each blocking section and why. 3a: `422 CLOSURE_INVALID`: unknown or missing `final_status`, `pass` while a finding is unresolved, or no disposition while a finding is unresolved. Retry with a body that differs from the captured outcome: `409 CLOSURE_OUTCOME_FIXED`. Before the freeze, with the review still "Notified": `409 CLOSURE_STALE` when `seen` differs from the stored state; `409 EXPORT_INCOMPLETE` from export's data checks; `503 REVIEW_TEMPLATE_UNAVAILABLE` when the Checklist Items cannot be read. 4a, after which the review is "Closure pending": `503 SVN_UNAVAILABLE` or `502 SVN_COMMIT_FAILED` (`source: "SVN"`), `503 EXPORT_TEMPLATE_UNAVAILABLE`, `503 REVIEW_TEMPLATE_UNAVAILABLE`, `409 EXPORT_INCOMPLETE`, or `500 EXPORT_GENERATION_FAILED` (`source: null`). Not the Author or Moderator, once sign-in lands: `403`; unauthenticated `401` |
| `GET /api/v1/review-packages/{reviewId}/closure` (Spring) | A participant: the Author, an assigned Reviewer, or the Moderator (`SEC-role-based-review-access`) | None | `200`: the ClosureRecord, pending or closed | Unknown id: `404 REVIEW_PACKAGE_NOT_FOUND`. Closure never started: `404 CLOSURE_NOT_FOUND`. `401`/`403` once sign-in lands |

**Example `200` body** (Synthetic Data):

```json
{
  "data": {
    "folder": "reviews/TKT-1001",
    "folder_link": "https://svn.example.invalid/repo/reviews/TKT-1001",
    "revision": "2041",
    "files": [
      "TKT-1001 Review Checklist.xlsx",
      "SYNCO-PRD100-RR-TKT-1001.docx",
      "TKT-1001-shared-code.diff",
      "TKT-1001-alpha-tests.diff"
    ]
  }
}
```

- 3a's checks are the use case's: a Jira Ticket key, at least one Diff, and a Changed File in every Diff. A valid Jira Ticket key is one safe SVN path segment: not empty, not `.` or `..`, and with no `/`, `\`, `@` (SVN's peg-revision marker), whitespace, or control character, so the commit stays inside `reviews/<ticket>` (`SI-svn-write`; decided by Oleh Zubariev on 2026-12-04, changed during the build). The export also refuses a package with no SVN Branch or no preselected Jenkins Build, which B1 and B3 need (changed during the build). The export also refuses a package whose `missing` list is not empty: a Changed File without a Revision (rev.md, 2a1) is never exported with column D blank. Blank Reviewer fields never block (3a4). A "Materials assembled" package passes all of these by construction, because 2a1 keeps a package "In preparation"; the checks stay because the API is the authority (section 8.2.5).
- The SVN commit message is `Export review <reviewId> for <ticket>`. It carries no personal data; the commit's SVN author is the Application's SVN account.

**The ClosureRecord** reads `{"review_id", "status", "final_status", "disposition", "findings_summary", "closed_by", "requested_at_utc", "closed_at_utc", "folder", "folder_link", "revision", "files"}`.

- `status` is "Closure pending" or "Closed".
- `findings_summary` holds `counts`, the number of findings by `resolution_status`, and `findings`, every finding with `finding_id`, `platform`, `resolution_status`, and `author_position` (`concur`, `dispute`, or `null`) as captured at step 3 (3a1). An unresolved finding is one whose status is `open` or `disputed`.
- `disposition` is `null` when none was given.
- `closed_at_utc`, `folder`, `folder_link`, `revision`, and `files` are `null` until the review is "Closed".
- No finding description, comment, or answer is in the record. Those go only into the committed documents.

**Closure checks.** All of them run before the freeze, so a review they refuse stays "Notified" and can still be fixed. Only failures that settings or SVN can fix, such as templates, generation, and the commit, happen after the freeze (4a).

- **Export's data checks first.** These are the export's 3a checks: the ticket key, Diffs, Changed Files, the `missing` list, the SVN Branch, and the preselected Jenkins Build. A failure gives `409 EXPORT_INCOMPLETE`, and the review stays "Notified". Rejected: finding the failure only at step 4, which would leave the review "Closure pending" with no way to fix the package.
- **Fresh state (section 8.2.8).** The request carries `seen`, what the closer's page showed:
  - `findings`: every finding as `{finding_id, version}`.
  - `sections`: every saved assessment as `{platform, reviewer_identity, state}`.
  
  If either differs from the stored state, the answer is `409 CLOSURE_STALE`, nothing changes, and the panel reloads. This way the disposition and the final status always cover the findings and results that are actually closed.
- **No sections.** A package with no Review Checklist, or with no tabs, gives `409 CLOSURE_SECTIONS_INCOMPLETE` ("no Review Sections"). It never closes with nothing assessed (`BR-reviewer-assessment-based-on-checklist`).
- **2a: a section is complete** when it has exactly one Reviewer's Section Assessment and that assessment's state is `pass`, `fail`, or `needs follow-up` (ass.md's resolved states). The sections are the tabs of the package's Review Checklist (ass.md).
  - A section that blocks closure is named as `<platform>: unassessed`, `<platform>: in progress`, `<platform>: deferred`, or `<platform>: assessed by several Reviewers`.
  - The last one blocks only until `OI-67` settles sign-off for several Reviewers.
- **3a:** every finding counts, because severity is not built (ass.md), so "major" cannot be told apart. `concurred` counts as addressed (`OI-69`, provisional).
  - With an unresolved finding, `final_status` must be `fail` or `closed-with-findings`, and `disposition` is required. That is the formal disposition of 3a2, under the provisional policy in `OI-71`.
  - With none, any `final_status` is allowed and `disposition` is optional.
  - `final_status` is the closer's choice. Nothing derives it from the section results.
- Text is trimmed, and a blank `disposition` counts as missing. No maximum length is set.
- The SVN commit message is `Close review <reviewId> for <ticket>`.

**Example closure `200` body** (Synthetic Data):

```json
{
  "data": {
    "review_id": "rev-6f1c",
    "status": "Closed",
    "final_status": "closed-with-findings",
    "disposition": "F-2 accepted for the next release under TKT-1044.",
    "findings_summary": {
      "counts": { "open": 0, "concurred": 1, "disputed": 1 },
      "findings": [
        { "finding_id": "F-1", "platform": "shared", "resolution_status": "concurred", "author_position": "concur" },
        { "finding_id": "F-2", "platform": "alpha", "resolution_status": "disputed", "author_position": "dispute" }
      ]
    },
    "closed_by": "Synthetic Author",
    "requested_at_utc": "2027-02-10T16:02:11Z",
    "closed_at_utc": "2027-02-10T16:02:13Z",
    "folder": "reviews/TKT-1001",
    "folder_link": "https://svn.example.invalid/repo/reviews/TKT-1001",
    "revision": "2107",
    "files": ["TKT-1001 Review Checklist.xlsx", "SYNCO-PRD100-RR-TKT-1001.docx", "TKT-1001-shared-code.diff", "TKT-1001-alpha-tests.diff"]
  }
}
```

### Error messages

What the Export panel shows the Author for each code; the code is shown in small text under the message, as on the review package page.

| Code | Message shown to the Author | Then the page |
|---|---|---|
| `REVIEW_PACKAGE_NOT_EXPORTABLE` | This package can be exported once its materials are assembled. | Reloads the package, showing its status |
| `EXPORT_TEMPLATE_UNAVAILABLE` | {the server's message} Nothing was exported. Ask the maintainer to check the template settings. | Nothing more |
| `EXPORT_INCOMPLETE` | The package cannot be exported yet: {the server's message}. | Nothing more |
| `EXPORT_GENERATION_FAILED` | The review documents could not be generated, so nothing was exported. Try again; if it keeps happening, report the code shown below. | Nothing more |
| `SVN_UNAVAILABLE` | SVN did not respond, so nothing was exported. Try Export again later. | Nothing more |
| `SVN_COMMIT_FAILED` | SVN refused the export, so nothing was exported. Ask the maintainer to check the SVN account's access to the review folder. | Nothing more |
| `REVIEW_PACKAGE_NOT_FOUND` and the shared codes | As on the review package page (rev.md, Error messages). | As there |
| `EXPORT_FILE_NOT_FOUND` (download) | That file is not in SVN at this export's Revision. Export again, then open the file. | Nothing more |
| `SVN_UNAVAILABLE` (download) | SVN did not respond, so the file could not be opened. Try again later. | Nothing more |
| `EXPORT_FILE_NOT_FOUND` (download, closure view) | That file is not in SVN at this closure's Revision, so it could not be opened. | Nothing more; a closed review cannot be exported again |

These rows live in `src/cls/exportArtifacts.ts` (the closure view's row as `closedDownloadMessage`, added 2026-12-06); the shared codes and the fallback stay in the trunk's `src/errors.ts`.

What the Closure panel shows (Spring). These rows live in `src/cls/closeReview.ts`.

| Code | Message shown | Then the page |
|---|---|---|
| `REVIEW_NOT_CLOSABLE` | {the server's message} Only a review whose Reviewers have been notified can be closed. | Reloads the package, showing its status |
| `CLOSURE_SECTIONS_INCOMPLETE` | The review cannot be closed yet. These sections are not resolved: {the server's message}. | Keeps the form; reloads the section list |
| `CLOSURE_INVALID` | The review could not be closed: {the server's message}. | Keeps the form |
| `CLOSURE_STALE` | The findings or section results changed since you opened this page. Check them, then close again. | Reloads the sections and findings; keeps the chosen status and disposition |
| `CLOSURE_OUTCOME_FIXED` | This review's outcome was already recorded and cannot be changed. Retry closing to finish it. | Reloads the closure |
| `CLOSURE_NOT_FOUND` | This review has not been closed. | Nothing more |
| `SVN_UNAVAILABLE`, `SVN_COMMIT_FAILED`, `EXPORT_TEMPLATE_UNAVAILABLE`, `REVIEW_TEMPLATE_UNAVAILABLE`, `EXPORT_INCOMPLETE`, `EXPORT_GENERATION_FAILED`, when GET `/closure` then reads "Closure pending" | The outcome is saved, but the evidence could not be retained, so the review is Closure pending: {the server's message} Retry closing later; if it keeps failing, ask the maintainer to check the templates and the SVN account's access. | Reloads the package and shows Retry closing |
| The same codes, when the review is still "Notified" (`EXPORT_INCOMPLETE` and `REVIEW_TEMPLATE_UNAVAILABLE` from the checks before the freeze) | The review was not closed, and nothing was saved: {the server's message} | Reloads the package |

(Changed during the build: the table first gave the "outcome is saved" message for every one of these codes. The API contract returns `EXPORT_INCOMPLETE` and `REVIEW_TEMPLATE_UNAVAILABLE` before the freeze too, when nothing is saved. So after any of these codes the panel reads GET `/closure`, and says the outcome is saved only when the review is "Closure pending" (section 8.2.1).)

### Field mapping

Provisional until Sumalee confirms the mapping (`OI-41`). Cell positions and generic headings come from the disguised copy of her templates; no wording from them is recorded here or in the code.

**Review Checklist.** Each Platform has its own tab, `Review Data - <Platform>`. Labels are in A1–A3, the header row is row 5, sub-headings are in row 6, and file rows start at row 7.

**Cells are found by their labels, not by fixed positions,** so a real template that shifts rows still fills correctly (`OI-41`):
- B1 and B3 are the cells right of the column-A cells reading `SVN Repository:` and `Jenkins test build:`.
- The header row is the row whose column A reads `Filename`, and file rows start two rows below it.
- Labels match after trimming spaces, ignoring case.
- A label found zero times or more than once on a tab is 2b (`EXPORT_TEMPLATE_UNAVAILABLE`); the export never writes to a guessed cell.

| Cell or column | Value | Source |
|---|---|---|
| B1, "SVN Repository" | The repository link of each `<category>/<platform>/branches/<svn_branch>` root the tab's Diffs touch, one per line in code, tools, tests order (provisional, `OI-41`) | Package `svn_branch` and Diffs, through `repository_link` |
| B3, "Jenkins test build" | Preselected Jenkins Build, as `#<number> <name> (<result>)` | Package `preselected_build` and `jenkins_builds` |
| A, from row 7 | File name of each Changed File, the last path segment. Two files with the same name in different Categories stay apart through column C, which holds the full path | Changed File `path` |
| C | Repository link | Changed File `repository_link` |
| D | Revision | Changed File `revision` |
| E | Last author; blank when SVN reported none (as rev.md shows it) | Changed File `last_author` |
| B (reason for file change), F onward (Reviewer, dates, checks, comments, responses, dispositions, final Revision and link) | Blank | Reviewer and Author fill these later (3a4); the reason belongs to the Author (`BR-author-owns-change-rationale`) |

- Rows are written from the Changed Files of the package's Diffs for that Platform, in path order. The checklist's file list therefore equals the Diffs' by construction (`BR-diff-checklist-match`).
- A tab for a Platform the change does not touch stays in the workbook with its headings, no rows, and B1 and B3 blank (`OI-44`), so the established format is unchanged (`CO-export-format-preserved`).
- Formulas, validations, and formatting in the template are kept; only the cells above are written.
- Each Platform's tab is found by a name ending in ` - <Platform>`, case-insensitive, not by its full name, because the template's tab names are not all spelled alike. A template with no tab, or more than one, for a Platform is 2b (`EXPORT_TEMPLATE_UNAVAILABLE`), never an export with a missing tab.

**Review Record.** Each field is the table row whose first cell's text equals the field's label below, after trimming spaces and ignoring case. Its value goes in the first cell to the right that is not part of the label cell when cells are merged. A label found zero times or more than once in the document is 2b; nothing is written to a guessed row.

Fill only these seven fields, from what the package holds; leave every other field, table, and checkbox as the template has it (`OI-41`, `OI-46`; `BR-review-record-fields` lists fields the system does not hold yet). A field the package holds no value for stays as the template has it, never filled with a substitute; its label must still be there (2b otherwise).

| Field | Value |
|---|---|
| Item under review | `<ticket key>: <ticket title> (branch <svn_branch>)`, from the package's stored Jira Ticket context and SVN Branch; blank for a package with no Jira Ticket context (one seeded at startup) |
| Jira Linked PR/CR Issue | The Jira Ticket key |
| Date opened | The package's `created_at` as a date (`YYYY-MM-DD`) in Central Time, `America/Chicago` (section 8.2.2), so 03:00 UTC is the day before; blank when the package has no `created_at` (seeded), never the export date |
| Author (the Participants row; the value goes in its Name column) | The package's `author_identity`; blank when it has none |
| Checklist Used | The exported checklist's file name |
| Supporting inputs | The committed Diff file names, then the preselected Jenkins Build as `#<number> <name> (<result>)`, one per line |
| SVN Link to Completed Review Package | `folder_link`, built with `repository_link("reviews/<ticket>")` before the commit |

Review type and method, the Reviewers, the other dates, expected outputs, findings, and notes stay blank: the system does not hold them. (Changed after this design merged, during the build: it filled only the Jira Linked PR/CR Issue, Checklist Used, and SVN Link fields.)

**Closure fields (Spring).** These are written only when closing. They are found by label exactly as above: trimmed, ignoring case, and a label found zero times or more than once is 2b. At closure a 2b error leaves the review "Closure pending" (4a). Everything closure captures goes into these documents, so the SVN commit alone holds the final record and retained evidence (POST-2).

*Review Checklist, per file row,* from the section's one Section Assessment, matching the row to the assessment's file by the Changed File path the row was written from:

| Column, found by its header-row label | Value |
|---|---|
| `Reviewer` | The assessment's `reviewer_identity` |
| `Review Date` | The assessment's `updated_at_utc` as a Central Time date (`YYYY-MM-DD`, section 8.2.2) |
| Each Checklist Item column under the merged `Compliance Check` heading, found as `ChecklistCriteria` finds it (ass.md) | The file's answer for that item, `Y`, `N`, or `N/A` |
| `Reviewer Comments` | The file's comment; blank when there is none |
| `Author Response`, `Moderator Decision`, `Escalation Outcome`, the final Revision and link | Blank. Author Responses are recorded per finding, not per file, and go in the Record. Moderator Decision and Escalation Outcome are not designed (`OI-15`, `OI-69`) |

*Review Record:*

| Where, found by its label | Value |
|---|---|
| `Date closed` (row) | `closed_at_utc` of the attempt that commits, as a Central Time date |
| `Reviewer 1`, `Reviewer 2`, … (Participants rows; the value goes in Name) | The Reviewers who saved a Section Assessment, sorted by name, one per row in row order. If there are more Reviewers than rows, the last row lists the rest, separated by `, ` |
| The paragraph directly after the `Notes` heading (a heading paragraph whose text is `Notes`) | A paragraph inserted before the template's own Notes text, which stays: `Final review outcome: <final_status>. Closed by <closed_by> on <Central date>.`, then, on a new line when there is one, `Disposition: <disposition>` |
| The findings table: the table whose header row has cells reading `#` and `Finding` | One row per finding in id order, unresolved or not. `#` gets `F-n`. `Finding` gets the description, then a new line `Status: <resolution_status>. Author: <concur, dispute, or no response>.` (3a1). `Decision`, `Action owner`, and `Due` keep the template's content; Decision's checkboxes are the Moderator's choice (`OI-15`). The table's template rows below the header are used first, and further rows are added by copying the last row's formatting. Template rows left over stay as they are |

- The Notes paragraph and the Finding cell are provisional places. The disguised template has no outcome row, and its Decision checkboxes do not match the finding statuses. `OI-72` asks Sumalee where these belong in her template.
- Fields the closure does not hold, such as Review held, Responses due, the Moderator's name, and Checklist returned?, stay as the template has them.

**Files and names.** Names are deterministic per Jira Ticket, so a repeat export replaces the same files (`OI-64`).

- Review Checklist: `<ticket> Review Checklist.xlsx` (provisional, `OI-66`).
- Review Record: `<prefix>-RR-<ticket>.docx`, where `<prefix>` is `REVVIEW_EXPORT_PREFIX`.
- Diffs: `<ticket>-<platform>-<category>.diff`, one per Diff (`BR-review-nine-parts`), holding the stored SVN-generated diff text unchanged (`BR-svn-diff-required`), encoded as UTF-8. The SVN adapter already decodes diffs as UTF-8, so a Diff that reached the package round-trips unchanged; a non-UTF-8 source file already fails at assembly, not here.
- **Stale Diffs at closure (`BR-diff-checklist-match`, `OI-64`).** Before committing, closure lists `reviews/<ticket>/`. In the same commit it removes every listed file whose name equals exactly one of the nine names `<ticket>-<platform>-<category>.diff`, built from the known Platforms and Categories (not a pattern match), and that it is not writing. A name such as `TKT-1001-notes-v2.diff` is never one of the nine. It removes nothing else: a file an Author added by hand stays (`BR-review-package-required`). Plain export removes nothing, as in v1.0.0.
- The export root `reviews` is fixed, not a setting, because the use case names it. The `.xlsx` and `.docx` files get no `svn:mime-type` property; SVN detects them as binary.

## Key decisions

_[Only the decisions a reader could not recover from the code. **Each one names what you chose, what you rejected, and why.**]_

**One atomic commit with `svnmucc` (POST-1, 4a2).** `svnmucc` creates the folder if needed, adds or replaces every file, and commits once, with no working copy. Rejected: a temporary working copy (`checkout`, `add`, `commit`), which takes more steps and disk for the same result. Rejected: `svn import`, which refuses files that already exist, so a repeat export would fail (`OI-64`).

**Templates come only from configured paths; synthetic templates come from a sandbox script.** Rejected: building look-alike templates in code when no path is set. A misconfigured server would then quietly export synthetic documents instead of reporting 2b, breaking `BR-review-package-exportable`. Rejected: committing templates to the repository, because the client's files are confidential and the repository may be public (`CO-public-repository`).

**Export reads the stored Review Package and does not re-read SVN or Jenkins.** The documents carry the evidence the participants saw (POST-2), and the commit is the only external call. Rejected: a fresh read at export time, which could put different evidence in the record than was reviewed and adds two more outage paths.

**"SVN did not answer" and "SVN refused" are separate errors (4a1, "as applicable").** `IntegrationRefused` covers an SVN that answered with an authorization or lock error. Rejected: `SVN_UNAVAILABLE` for both, which would tell the Author to retry when the fix is the account's access.

**Only "Materials assembled" is exportable (`OI-40`, provisional).** The provisional answer reads "Materials assembled or later". "Pending build validation" is a sibling state, not a later one, and has no preselected Jenkins Build for B3. Rejected: also exporting it with B3 marked as having no build. Closure states do not join the list: a closed review's documents are written by closure, and a plain export would replace them with blank Reviewer columns (see the closure decisions below).

**Export has its own `cls` module and route.** Rejected: adding the route to the `rev` router. Export and Review Preparation are separate components (section 5.2), and a separate module avoids colliding with PR #65.

**A lost commit response reports a failure even if SVN committed.** Accepted, because a repeat export replaces the same files (`OI-64`), so retrying is safe. Rejected: querying SVN afterwards to discover the commit, which needs a second write-side protocol for a rare case.

**Downloads read the file back from SVN at the export's Revision (step 5, POST-1; amended 2026-12-05).** The Author opens exactly what was committed, and a later export cannot change what an earlier result opens. Rejected: returning the files inside the export's response, because base64 enlarges them by a third and says nothing about what SVN holds. Rejected: keeping the generated bytes in memory after export, because that copy is not the committed one, a restart loses it, and it is a second store of artifacts (sections 8.2.7 and 8.2.8).

**Only this package's export file names can be downloaded.** The server builds the allowed names from the package with the export's own naming, so the route can read only the files that export produces under `reviews/<ticket>/`. Rejected: any name in the folder, which would need its own path guard and widens what the route can read.

**The browser fetches the file and saves it, rather than following a plain download link.** A failure then shows the panel's message, instead of saving a JSON error under the name `TKT-1001 Review Checklist.xlsx`, and the download keeps working if sign-in sends a header rather than a cookie. Rejected: a plain `<a href download>` link, which is simpler but has both of those failures.

**A download returns the file, not the envelope.** Rejected: base64 inside `{"data": …}`, which the browser must decode before saving and which enlarges the file by a third. Errors still use the envelope, so the panel reads them the same way as the export's.

### Closure decisions (Spring)

**The retained evidence is the closure's SVN commit, made through Export (step 4, POST-2).** Closure commits the filled documents and the Diffs to `reviews/<ticket>/`, the client's existing location for review packages. Specification section 7.3 already says the package is produced at closure. Rejected: building the Artifact Store now, because it has no engine and would add a storage service, which needs the team's agreement (`MNT-single-maintainer`). Rejected: a snapshot kept only in the review store, which is in memory and lost on restart. Whether SVN is the right retention place is asked in `OI-73`, together with `OI-24`.

**Everything closure captures is written into the committed documents.** The final status, disposition, closer, and date go in the Record's Notes. Each finding's description, status, and Author position go in the Record's findings table. The Reviewers' answers and comments go in the checklist. Rejected: keeping the outcome only in the in-memory ClosureRecord, which would leave the retained evidence without its final record (POST-2). Where these belong in the real template is `OI-72`.

**The review moves to "Closure pending" before the commit, in the same lock hold as the checks.** This freezes the assessments and findings: ass.md's writes require "Notified". Rejected: committing first and changing the status afterwards, because an assessment saved between the check and the commit would be missing from the evidence or would contradict it.

**Every step 4 failure leaves the review "Closure pending",** whether it is a template, generation, or SVN failure (4a: "evidence retention is unavailable"). Rejected: returning a template or generation failure to "Notified", which would reopen assessment after the outcome was captured.

**The outcome is fixed once the review is "Closure pending"; a retry repeats only the commit (4a2).** Rejected: letting a retry send a new outcome, which would change the retained outcome with only the first Audit Event to show for it. A closer who wants a different outcome cannot get one here: reopening a review is not designed.

**The closer chooses `final_status`; only 3a constrains it.** Rejected: deriving it from the section results, which no rule defines. Rejected: refusing closure while any finding is unresolved, which ignores 3a2's "or be closed with formal disposition". The provisional policy is in `OI-71`.

**A section assessed by several Reviewers blocks closure (2a) until `OI-67`.** One checklist row holds one Reviewer's answers. Rejected: a merge rule such as joined names, or answers kept only where the Reviewers agree, which would invent the client's sign-off format.

**Closure removes stale Diff files, and only those.** Rejected: leaving them, which makes the retained folder contradict its checklist (`BR-diff-checklist-match`). Rejected: removing every file closure does not write, which would delete files the Author added (`BR-review-package-required`).

**Jira's In Close Out transition and Closure notifications are not built.** The glossary's Review Closure includes both, but no step of `UC-CLS-close-review` does, and the specification has no Jira write interface (`SI-jira-read` only). Asked in `OI-74`.

**Implementation rules** (to keep from guessing):

- **Closure, the template read.** ass.md judges completeness against the template's current Checklist Items, so `ClosureService` reads `ChecklistCriteria` for each section's Platform *before* taking the repository lock, and passes the items in. A failed read gives `503 REVIEW_TEMPLATE_UNAVAILABLE`, and the review stays "Notified". Rejected: trusting each assessment's stored result, which could close a section with unanswered items. The template is not held open across the lock.
- **Closure, atomicity.** `begin_closure` runs the status, export data, `seen`, 2a, and 3a checks against the assessments and findings it holds, then saves the ClosureRecord, the status "Closure pending", and the `closure pending` Audit Event, all in one hold of the repository lock. `finish_closure` saves the commit's details, the status "Closed", and the `review closed` Audit Event the same way. ass.md's `save_assessment` and `save_comment` re-check "Notified" inside the same lock, so no write lands after the freeze.
- **Closure, audit (section 8.2.9).** The actions are `closure pending` and `review closed`. `result` is the final status, plus ` r<Revision>` for `review closed`. The actor is the closer for `closure pending`, and the person who made the successful attempt for `review closed`. Failed attempts leave a log line, not an Audit Event, because the status does not change.
- **Closure, who closed it.** `closed_by`, and the "Closed by" line in the Record, name the person who captured the outcome at step 3. A person who only retried appears as the actor of the `review closed` Audit Event. The record and the audit log therefore agree: one person closed the review, and another finished retaining it.
- **Closure, the date closed.** The clock is read once per attempt, before generating. That value is written as Date closed and stored as `closed_at_utc` when the commit succeeds.
- **Closure, commit.** The commit uses export's one-at-a-time lock and its confirmed-commit and refused-versus-unavailable rules. Inside that lock, closure first re-reads the package and continues only if it is still "Closure pending". Otherwise it answers `409 REVIEW_NOT_CLOSABLE`, so two retries at once give one commit and one `review closed` event. `list_files` runs inside the same lock just before the commit. If the folder changes between the listing and the commit, `svnmucc` fails to remove a file that no longer exists. That is a 4a failure, and a retry lists the folder again.
- **Closure, documents.** They are generated from the package and the stored assessments and findings. Nothing is re-read from SVN or Jenkins, as for export. A Section Assessment's answers to items no longer in the template are not written (ass.md).
- **Closure, retry.** A retry with a body equal to the captured outcome is accepted as a retry; a different one gets `409 CLOSURE_OUTCOME_FIXED`.
- **Closure, the closer.** Before sign-in, the closer is the server-configured synthetic Author. "Moderator" becomes checkable once the Identity component knows the role. Sign-in has since landed as one shared demo account ([design/identity.md](identity.md)). The closer stays the synthetic Author (`closer_identity` in `app/cls/router.py`), as ass.md's Reviewer stays synthetic, rather than the verified user id (decided by Oleh Zubariev on 2026-12-06, during the build). The closure routes sit in the export router, so the existing sign-in and review-access checks cover them.
- **Closure, a retry's body (added during the build).** A retry with no `final_status` and no `disposition` is a plain retry. If either is present, both are compared with the captured outcome, a missing field counting as none and the disposition trimmed; any difference is `409 CLOSURE_OUTCOME_FIXED`.
- **Closure, the order of the first checks (added during the build).** An unknown id (`404`) and a status other than "Notified" or "Closure pending" (`409 REVIEW_NOT_CLOSABLE`) are answered before the Checklist Items are read, so a missing template never hides them. If the package's sections differ, under the lock, from the ones whose items were read, the answer is `409 CLOSURE_STALE`.
- **Closure, "Closed" inside the commit lock (added during the build).** `ExportService.commit` takes `before` and `after`, both run inside the one-at-a-time lock. Closure re-checks "Closure pending" in `before` and calls `finish_closure` in `after`. Otherwise a second retry could pass the re-check between the first one's commit and its `finish_closure`, and commit again.
- **Closure, the Reviewer rows (added during the build).** The Record's `Reviewer 1`, `Reviewer 2`, … are found in order until the next label is missing. `Reviewer 1` must be there (2b otherwise). Each Checklist Item column in the checklist is found with `item_columns` in `app/ass/criteria.py`, the same lookup assessment uses.
- **Closure, logging.** One line per attempt: review id, outcome, code, and Revision on success. Never the disposition, descriptions, answers, or comments (section 8.2.7).
- The documents are built in memory and handed to the adapter. `svnmucc put` reads each file's content from a file (stdin carries only one stream, already used for the password), so the CLI adapter writes them to a private temporary folder (Python's `tempfile`) for the one `svnmucc` call and removes it afterwards, whether the commit succeeded or not. Nothing else is written to the server's disk. (Changed during the build, decided by Oleh Zubariev on 2026-12-04.)
- `commit_files` creates `reviews/` and `reviews/<ticket>/` when they are missing (`SI-svn-write`), and nothing outside them.
- **Confirmed commit only (4a2).** Success is a zero exit status *and* `svnmucc`'s `r<N> committed` line, from which the Revision is read. Anything else, including a zero exit without that line, raises `IntegrationUnavailable("SVN")` and is never reported as success.
- **Refused versus unavailable (4a1).** `IntegrationRefused` is raised when `svnmucc` exits with an SVN error reporting failed authorization or a lock. An out-of-date refusal cannot happen, because `svnmucc put` sends no base revision. Network errors, timeouts, and every other failure are `IntegrationUnavailable`. The sandbox contract test pins the exact error codes it observes, so the list comes from SVN, not from memory. Misclassifying gives the Author the wrong advice but never reports a failure as success. The `file://` sandbox can produce only the lock refusal, `E160037`, which the contract test observes. `E170001` (authorization failed, `svn://`) and `E175013` (access forbidden, `https://`) are Subversion's documented codes for a read-only account. They are in the list but not observed yet, and the first export against a write-restricted server should confirm them (`OI-65`). (Changed during the build.)
- **Sign-in.** The export route has no exemption: whatever sign-in protects the other `/api/v1` routes protects this one. The per-Author check is added when the authenticated identity is compared with the package's Author (`OI-48`); with one account, sign-in alone stands in for it.
- **Template settings are optional at startup.** Section 8.2.6 stops the Application for a missing *required* setting. These settings are required by export alone, so their absence is reported as 2b at export time, without stopping review preparation.
- The 2b message names "Review Checklist template" or "Review Record template", never the path. A template file that cannot be opened as Excel or Word is 2b, not 3b.
- The checklist and record are generated before any SVN call. A 2b, 3a, or 3b failure therefore never reaches SVN.
- Exports run one at a time per Application (a lock), so two clicks cannot interleave commits for the same folder.

## Data model

_[The **change** this area makes to the data. If nothing changes, say "No change" and give the reason.]_

**Closure (Spring)** adds two Review Package statuses, "Closure pending" and "Closed", and one ClosureRecord per review, stored in the in-memory repository beside the package. Storage remains the in-memory repository, so the ClosureRecord is a working copy; the SVN commit is the durable record. Moving to PostgreSQL is a separate, later change for every area.

```mermaid
erDiagram
    REVIEW_PACKAGE ||--o| CLOSURE_RECORD : "closed by"
    REVIEW_PACKAGE ||--o{ AUDIT_EVENT : records
    CLOSURE_RECORD {
        string review_id PK, FK
        string final_status "pass, fail, closed-with-findings"
        string disposition "required with unresolved findings"
        json findings_summary "counts, and each finding's id, platform, status, author position"
        string closed_by
        datetime requested_at_utc
        datetime closed_at_utc "null while pending"
        string folder "null while pending"
        string revision "null while pending"
    }
```

```mermaid
stateDiagram-v2
    Notified --> ClosurePending: close, checks pass (steps 2-3)
    ClosurePending --> ClosurePending: retention fails (4a1)
    ClosurePending --> Closed: SVN confirms the commit (steps 4-5, 4a2)
    Closed --> [*]
```

`ClosurePending` is the status string "Closure pending". Earlier statuses are rev.md's. The "Notified" value is added by the `ASS` build ahead of `UC-NOT-notify-reviewers`, which will own the transition into it (ass.md).

**Export (v1.0.0):**

One change: `ReviewPackage` gains `created_at` (UTC, `None` for a package seeded at startup), set by `ReviewCreationService` from its replaceable clock, for the Review Record's Date opened (added during the build; `design/rev.md`'s data model does not show it yet). Otherwise export reads the stored Review Package and persists nothing; the SVN commit, with its Revision, is the durable record of the export. When auditing lands (POST-3), the export Audit Event reuses the in-memory `AuditEvent` and replaceable clock that PR #65 adds for review creation; no second audit model is designed here. The download amendment stores nothing: every download is read from SVN.

## Reuse & cross-cutting

_[Which existing services, components, and conventions this area uses rather than rebuilding.]_

- Error handling: section 8.2.1, one translation in `backend/app/errors.py`; `IntegrationUnavailable("SVN")` already becomes `503 SVN_UNAVAILABLE`.
- API conventions: section 8.2.3, the envelope; the route sits under `/api/v1/review-packages/{reviewId}` beside `assembly`.
- Code conventions: section 8.2.4. The area lives in `app/cls/`, and SVN is reached only through `app/integration/`.
- Validation: section 8.2.5. The server's eligibility and 3a checks are authoritative; the disabled Export button is a convenience.
- Configuration and secrets: section 8.2.6. Template paths and the prefix are settings; SVN credentials are the adapter's existing environment settings. The production SVN account must be able to write (`SI-svn-write`, `OI-65`).
- Logging: section 8.2.7. One line per export with the request id, review id, outcome, and code; never document or diff content.
- Persistence and concurrency: section 8.2.8. Export persists nothing; the one-at-a-time lock prevents interleaved commits. Closure's checks and each status change happen in one repository lock hold.
- Auditing: section 8.2.9. Closure uses the existing `AuditEvent` and the replaceable clock (`app/rev/clock.py`) for `requested_at_utc`, `closed_at_utc`, and both events.
- Time: section 8.2.2. Stored in UTC; the Review Date, Date closed, and closure view are shown in Central Time.
- Testing: section 8.2.10. Synthetic Data, the SVN fake, and a sandbox contract test for the CLI commit. Tests use FastAPI's `TestClient` as the existing tests do.
- Frontend: the trunk's `request` and `messageFor`, as the review package page does.

## Tests

_[One row per flow: the main success scenario and **every** extension this document realizes. No code.]_

| Use case, flow | Level | Asserts |
|---|---|---|
| UC-CLS-export-review-artifacts main, steps 1–5 | integration | A "Materials assembled" Synthetic Data package gives `200` with `folder` `reviews/<ticket>`, `folder_link`, `revision`, and `files` in commit order. The SVN fake received exactly one commit into that folder holding the checklist, the record, and one Diff file per Diff, whose text equals the stored Diff |
| Step 3, checklist content | unit | Each touched Platform's tab lists its Changed Files from row 7 with name, link, Revision, and last author. B1 and B3 are filled. Column B and F onward are blank. An untouched Platform's tab is present and empty. Each tab's files equal that Platform's Diff files (`BR-diff-checklist-match`) |
| Step 3, record content | unit | The seven fields hold the item under review, the ticket key, the Central date opened, the author, the checklist file name, the Diff file names and the preselected build, and the folder link; every other field is unchanged from the template. 03:00 UTC gives the previous day's date. A package without `created_at`, Jira Ticket context, or author leaves those fields blank |
| Step 3, file names | unit | Names follow the Files and names rules with the configured prefix |
| 2a, status | integration | "In preparation" and "Pending build validation" give `409 REVIEW_PACKAGE_NOT_EXPORTABLE`; the SVN fake received no commit |
| 2a, authorization | integration, when `SEC-authenticated-access` lands | A non-Author gives `403` and an unauthenticated user `401`; no commit |
| 2b | unit | A missing path, a missing file, an unreadable file, and a checklist template without exactly one tab per Platform, for each template in turn, give `503 EXPORT_TEMPLATE_UNAVAILABLE` naming that template; no commit |
| 3a | unit | No Diffs, a Diff without Changed Files, or a non-empty `missing` list gives `409 EXPORT_INCOMPLETE` naming the gap; no commit. A package with every Reviewer field blank exports (3a4) |
| 3b | unit | A writer that raises gives `500 EXPORT_GENERATION_FAILED`; no commit |
| 4a, SVN did not answer | integration | An SVN fake failing `commit_files` gives `503 SVN_UNAVAILABLE` with `source: "SVN"`, never a `200` |
| 4a, SVN refused | integration | An SVN fake refusing gives `502 SVN_COMMIT_FAILED` with `source: "SVN"` |
| 4a2, unconfirmed commit | unit, CLI adapter | `svnmucc` exiting zero without an `r<N> committed` line raises `IntegrationUnavailable`, never a Revision |
| Label lookup (`OI-41`) | unit | A checklist or record template with a label moved to another row still fills the right cell; a label missing or repeated gives 2b and no commit |
| Repeat export (`OI-64`) | integration | A second export commits again into the same folder with the same names and returns a new Revision |
| Unknown package | integration | `404 REVIEW_PACKAGE_NOT_FOUND`; no commit |
| `SI-svn-write`, the CLI commit | contract test against the local SVN sandbox, skipped when `svnmucc` is absent | The files appear under `reviews/<ticket>/` in one Revision; a second export replaces them in the next Revision; a refused commit raises `IntegrationRefused` |
| Page: Export panel | unit (Vitest) | `canExport` is true only for "Materials assembled". `messageFor` gives each Error messages row, including the server's message where shown. `exportArtifacts` returns the success data unchanged |
| Step 5, download after export | integration | After an export, a GET for each returned name at the returned Revision gives `200`. The body equals the bytes the SVN fake committed, with the `Content-Type` for its extension and an `attachment` disposition carrying the file name |
| Download, name not this package's | integration | `../x`, another ticket's checklist name, and an unknown name give `404 EXPORT_FILE_NOT_FOUND`; the fake received no `read_file` |
| Download, absent at that Revision | integration | A Revision before the export gives `404 EXPORT_FILE_NOT_FOUND` |
| Download, bad Revision | integration | A missing `revision`, `0`, `-1`, `abc`, and a number above 2147483647 give `422 VALIDATION_FAILED` |
| Download, SVN did not answer | integration | An SVN fake failing `read_file` gives `503 SVN_UNAVAILABLE` with `source: "SVN"` |
| Download, unknown package | integration | `404 REVIEW_PACKAGE_NOT_FOUND` |
| Download, unsafe Jira Ticket key | integration | A package whose key is `..` or holds `/` gives `404 EXPORT_FILE_NOT_FOUND`; the fake received no `read_file` |
| Download, the CLI read | contract test against the local SVN sandbox, skipped when `svn` is absent | After a sandbox export, `read_file` of the `.xlsx` returns bytes identical to those committed; a path that does not exist, and a Revision above the head, return `None`; the password never appears in the command line |
| Page: download | unit (Vitest) | `downloadFile` requests the right URL, with the name URL-encoded, and returns the Blob on `200`; returns the envelope's error on `404` and `503`, and `API_UNREACHABLE` on a rejected fetch. `downloadMessage` gives the two download rows, and the export's rows for every other code. Saving the Blob is checked manually, because there is no DOM test library |
| `FR-EXPORT-legacy-format` verification | manual, end to end | Against the sandbox with the synthetic templates: export a package, then open both files in Excel and Word and see the Diffs in the same SVN Revision. Recorded in the pull request under How it was verified |
| UC-CLS-close-review main, steps 1–5 | integration | A "Notified" Synthetic Data package whose every section has one Reviewer's `pass` and no findings, closed with `pass`, gives `200` with status "Closed" and the clock's `requested_at_utc` and `closed_at_utc`. The SVN fake received exactly one commit into `reviews/<ticket>` with the checklist, record, and Diffs. Two Audit Events, `closure pending` then `review closed`, carry the closer, the result, and the clock's UTC times and no text. GET `/closure` returns the same record |
| Close, checklist content | unit | Each touched tab's file rows hold the Reviewer, the Central Review Date (03:00 UTC gives the previous day), each item's Y/N/N/A in the column whose `Compliance Check` item name matches, and the comment. Author Response onward is blank. An untouched tab stays empty. Without a closure, the output equals export's |
| Close, record content | unit | Date closed is the Central date of `closed_at_utc`. Reviewer 1 and 2 hold the names in sorted order, and a third Reviewer is added to the last row after `, `. The paragraph after `Notes` holds the final status, closer, and date, then the disposition, and the template's own Notes text stays. The findings table has one row per finding, each with `F-n`, its description, and `Status: … Author: ….`, and the Decision checkboxes are unchanged. More findings than template rows adds rows |
| Close 2a | integration | A section unassessed, `in progress`, `deferred`, or assessed by two Reviewers each gives `409 CLOSURE_SECTIONS_INCOMPLETE` naming it; the status, the store, and the Audit Events are unchanged, and there is no commit |
| Close 3a | integration | An `open` or `disputed` finding with `pass` gives `422 CLOSURE_INVALID`. The same with `closed-with-findings` and no or a blank disposition also gives `422`. With `closed-with-findings` or `fail` and a disposition it gives `200`, `findings_summary` lists the findings with their statuses, and the Record lists them. A `concurred` finding with `pass` and no disposition gives `200` |
| Close 4a and retry | integration | SVN not answering, SVN refusing, a missing template, a missing closure label (`Notes`, the findings header, `Reviewer`), and a writer that raises each give their export code, status "Closure pending", the ClosureRecord saved with the outcome, and one `closure pending` Audit Event. A retry with no body against a working fake then gives `200` "Closed", the captured outcome in the Record, and one `review closed` event |
| Close, refused before the freeze | integration | Each of these leaves the review "Notified", with no ClosureRecord, no Audit Event, and no commit: a non-empty `missing` list gives `409 EXPORT_INCOMPLETE`; a finding recorded or a section result changed after the `seen` lists were read gives `409 CLOSURE_STALE`; no template configured gives `503 REVIEW_TEMPLATE_UNAVAILABLE`; a package with no Review Checklist gives `409 CLOSURE_SECTIONS_INCOMPLETE`. A section saved as `pass` whose template later gained an item gives `409 CLOSURE_SECTIONS_INCOMPLETE` naming it `in progress` |
| Close, concurrency | integration | Two retries of one "Closure pending" review at once give one commit, one `review closed` event, and `409 REVIEW_NOT_CLOSABLE` for the second. When someone else retries, `closed_by` stays the person who captured the outcome, and the retrier is the actor of the `review closed` event |
| Close, outcome fixed | integration | From "Closure pending", a body with a different `final_status` or `disposition` gives `409 CLOSURE_OUTCOME_FIXED`; nothing changes. The same body as captured is accepted as a retry |
| Close, freeze | integration | Saving an assessment, recording or editing a finding, or an author response while "Closure pending" or "Closed" gives `409 REVIEW_NOT_OPEN_FOR_ASSESSMENT` (ass.md) |
| Close, stale Diffs | integration, and the SVN contract test | The folder holds `<ticket>-beta-tests.diff`, `<ticket>-notes-v2.diff`, and `notes.txt` from earlier, and the package has no beta Diff. One closure commit removes only `<ticket>-beta-tests.diff`, keeps the other two, and writes the rest. If the folder changes between the listing and the commit, the commit fails as 4a and a retry succeeds |
| Close, not closable | integration | "Materials assembled" and "Closed" give `409 REVIEW_NOT_CLOSABLE` naming the status. Unknown id gives `404 REVIEW_PACKAGE_NOT_FOUND`. GET `/closure` before any closure gives `404 CLOSURE_NOT_FOUND` |
| Close, plain export after closure | integration | Exporting a "Closure pending" or "Closed" package gives `409 REVIEW_PACKAGE_NOT_EXPORTABLE`; no commit |
| Close, roles | integration, when `SEC-authenticated-access` lands | A Reviewer or a non-participant gets `403` on POST; a non-participant gets `403` on GET |
| Page: Closure panel | unit (Vitest) | `canClose` is true only for "Notified" and "Closure pending". The disposition field is required when a finding is `open` or `disputed`, and `pass` is not offered then. `messageFor` gives each closure Error messages row |
| `UC-CLS-close-review` verification | manual, end to end | In the sandbox with the synthetic templates, assess ass.md's seeded "Notified" package, record one finding and dispute it, then close it as `closed-with-findings`. Open both files from the committed Revision, on the deployed demo through the closure view's download controls, and see the answers, outcome, disposition, and finding statuses. Recorded in the pull request |

## Changes to the architecture-of-record

_[List each change to the architecture-of-record in one line, or "None".]_

Export: section 8.2.3 (download amendment, 2026-12-05): a file download returns the file itself on success, as an attachment; its errors keep the envelope. Shown in `backend/app/cls/router.py`. Otherwise none for export. Export, the Integration Gateway, and the Artifact Store are already in section 5.2. The SVN adapter's new write operation is a specification change instead: `SI-svn-write` and the amended `DE-svn-interface`, made on this branch.

Closure: section 5.2's `CLS` row adds Review Assessment to Depends on, because closure reads Section Assessments and findings. It also notes that the retained evidence set is committed to SVN through Export until the Artifact Store exists.

## Open questions & risks

_[What this design could not settle and who can, and what could go wrong that you are accepting.]_

- **Auditing is deferred (POST-3).** The team's scope decision of 2026-12-01 moved `FR-AUDIT-action-log` to the Spring release. The use case and architecture section 8.2.9 still require it, and `docs/traceability.md` still lists `FR-AUDIT-action-log` under `v1.0.0`; updating that row is left to its owner. Until audit lands, an export leaves a log line and an SVN commit, but no Audit Event.
- **Write access to production SVN is unconfirmed (`OI-65`).** Every earlier SVN setting assumed a read-only account. Without a write-capable account, export cannot run outside the sandbox.
- **Deployed templates.** The deployed server must run the sandbox template script and set both template paths, or every export there fails with `503 EXPORT_TEMPLATE_UNAVAILABLE`. Ethan's deploy steps need to include this. At handoff, Sumalee points the same settings at her real templates.
- **Real templates may differ from the disguised copy** in cell positions or tab names (`OI-41`, `OI-44`). The Field mapping table is the part to adjust.
- **Stale Diffs on a repeat export.** A later package for the same Jira Ticket with fewer Diffs leaves earlier Diff files in the folder, which then no longer matches the checklist. v1.0.0 removes nothing; tracked in `OI-64`.
- **Provisional client answers this design builds on:** `OI-40` (status), `OI-41` (B1 is the SVN Branch link; seven Review Record fields), `OI-48` (Author only), `OI-64` (repeat export replaces), and `OI-66` (checklist file name).
- **Downloads on the deployed demo last only until the server restarts.** The `file://` repository lives in the container, as the in-memory packages do. A restart resets both, so the links in an earlier result then give `404 EXPORT_FILE_NOT_FOUND`.
- **Who may download beyond v1.0.0.** Reviewers will need the files in the Spring release; v1.0.0 gives the route the same access as export. Production SVN's read account must also be able to read `reviews/`. It already reads the code, tools, and tests trees; noted with `OI-65`.
- **PR #65 overlaps.** It changes `app/rev/models.py`, `app/rev/repository.py`, and `ReviewPackagePage.tsx`. Build after it merges.
- **Out of scope for v1.0.0:** exporting from any other status, choosing a different build than the preselected one, filling Review Record fields beyond the seven above, removing files from the SVN folder, and auditing. (Closure, in Spring, removes stale Diff files.)

**Closure (Spring):**

- **Build order.** PR #72 → the `ASS` build → `SEC-authenticated-access` → closure. Until `UC-NOT-notify-reviewers` is built, only ass.md's seeded package and test packages are "Notified", so a package created in the app cannot be closed. Each seeded package closes once per Application run; a restart seeds it again.
- **Provisional client answers this design builds on:**
  - `OI-71`: closing with unresolved findings needs `fail` or `closed-with-findings` plus a disposition.
  - `OI-69`: `concurred` counts as addressed.
  - `OI-67`: several Reviewers on a section block closure.
  - `OI-72`: the outcome goes in Notes and the finding status in the Finding cell.
  - `OI-73`: SVN is the retention location.
- **Client questions raised by this design** (in [OPEN-ISSUES.md](../requirements/OPEN-ISSUES.md)): `OI-71` to `OI-74`. `OI-74` asks whether closure also moves the Jira Ticket to In Close Out and notifies Relevant Users, as the glossary's Review Closure says. That would need a Jira write interface the specification does not have.
- **Retention period (`OI-24`).** Closure deletes nothing, and SVN keeps every Revision, so any retention period is met until one is stated.
- **A second Reviewer's assessment blocks closure until `OI-67` is answered (accepted risk).** Any second assessment on a section blocks it, even one only `in progress`, and ass.md has no way to withdraw an assessment. A review in that state cannot close. Rejected: a withdraw action, which no use case asks for, and a rule that ignores unresolved second assessments, which would invent the sign-off policy `OI-67` asks about. `OI-67` now records this consequence so the client sees the cost of waiting.
- **Roles wait for sign-in.** "Moderator" means *that review's* Moderator (`SEC-role-based-review-access`), but the package has no Moderator, and there is no Reviewer assignment yet. Both checks are built with the Identity component, never as a global role. Until then, every participant can read GET `/closure`. Whether Reviewers may see the outcome, and whether the Author may close their own review, are `OI-15` and `OI-71` questions.
- **"Closure pending" has no way out except success.** If SVN write access is never granted (`OI-65`), a review stays pending. Reopening a review and cancelling a closure are not designed.
- **The in-memory ClosureRecord is lost on restart.** The committed documents keep the outcome, but a review left "Closure pending" when the Application restarts loses its captured outcome, along with every other stored package. This goes away when storage moves to PostgreSQL.
- **PR #71 also edits this document** (export download). Whichever of the two merges second resolves the conflict.
- **Out of scope:** reopening a closed review and Review Rounds; the Moderator Decision and Escalation Outcome (`OI-15`); severity; the Jira transition and notifications (`OI-74`); cancelling a pending closure.

---

## Working this document with your agent

_[Delegate: drafting the diagrams; listing the existing files a class should extend; filling the contract rows; proposing the test row for each extension; checking that every identifier this document cites exists._

_Keep human: which side of the "would a wrong guess break something" line each detail falls on; every key decision; and the approval, which is a teammate's review of the pull request._

_**The specific failure to watch for: scope that nobody asked for.** Read the sequence labels: every interaction should name the use case step it implements.]_

---

## The questions test (before you open the pull request)

_[Start a **fresh** agent session in plan mode. Give it only the use case, the business rules it cites, the architecture-of-record's section 8, and this document, and ask:_

> _List every point you would still have to guess to implement `UC-CLS-export-review-artifacts` (or `UC-CLS-close-review`, giving it design/ass.md too). For each, say what you would guess and whether a wrong guess could violate a requirement. Do not write code._

_For each item, either fix this document or keep the guess with one line saying why a wrong guess breaks no requirement. Paste the list into the pull request description under How it was verified, inside a collapsed `<details><summary>Questions test</summary> … </details>` block.]_
