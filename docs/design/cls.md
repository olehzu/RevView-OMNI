# Review Closure Design

**Project:** RevView/OMNI
**Team:** Team 8
**Area:** `UC-CLS`

> **Realizes:** [`UC-CLS-export-review-artifacts`](../requirements/use-cases.md#uc-cls-export-review-artifacts-export-review-artifacts-to-svn) (main success scenario; extensions 2a, 2b, 3a, 3b, 4a; POST-1 and POST-2; step 5's opening of each committed file, amended 2026-12-05), and with it `FR-EXPORT-legacy-format` ([specification](../requirements/software-requirements-specification.md#52-non-use-case-functional-requirements), [build-context issue #48](https://github.com/olehzu/RevView-OMNI/issues/48)). **Not in the v1.0.0 slice:** POST-3 and the use case's closing line on auditing unsuccessful attempts, by the team's scope decision of 2026-12-01 that moved `FR-AUDIT-action-log` to the Spring release (see Open questions & risks).
> **Depends on:** `BR-review-package-exportable`, `BR-diff-checklist-match`, `BR-review-nine-parts`, `BR-svn-diff-required`, `BR-author-owns-change-rationale` ([business rules](../requirements/business-rules.md)); `CO-export-format-preserved`, `CO-public-repository`, `CO-sandbox-development`, `SEC-no-production-credentials-in-development`, `SEC-authenticated-access`, `SEC-role-based-review-access`, `SI-svn-write` ([specification](../requirements/software-requirements-specification.md)); [architecture-of-record](architectural-design.md) sections 5.2 (Export, Integration Gateway), 8.1, and 8.2.1–8.2.8 and 8.2.10; the stored Review Package of [design/rev.md](rev.md)
> **See:** [use cases](../requirements/use-cases.md), [specification](../requirements/software-requirements-specification.md), [architecture-of-record](architectural-design.md), [glossary](../requirements/project-glossary.md), [open issues](../requirements/OPEN-ISSUES.md)
> **Designed against:** `f065e8d` (`main`, merged PR #66). [PR #65](https://github.com/olehzu/RevView-OMNI/pull/65) is open and changes the same Review Package model, repository, and page; build this after it merges. The download amendment (2026-12-05) is designed against `eff2b2c` (`oleh/48-export-review-artifacts`, [PR #70](https://github.com/olehzu/RevView-OMNI/pull/70), unmerged); build it after #70 merges.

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
        <<new>>
        +export(reviewId) ExportResult
        +read_file(reviewId, name, revision) bytes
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
        <<reused>>
        +get(reviewId) ReviewPackage
    }
    class SvnAdapter {
        <<reused, extended, interface>>
        +find_branches(ticketKey) List~str~
        +changed_files(branch) List~SvnChangedFile~
        +repository_link(path) str
        +commit_files(folder, files, message) str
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

- Tests: `tests/test_cls_export.py` (new); `tests/test_svn_cli_commit.py` (new; the CLI commit's outcome with `svnmucc` replaced, so it runs where Subversion is not installed); `tests/test_svn_cli_sandbox.py` (extended for the commit).

Added by the download amendment (2026-12-05):

- `app/integration/svn.py` (extended): `read_file(path, revision)` returns the file's bytes at that Revision, `None` when SVN reports that the path does not exist there, and raises `IntegrationUnavailable("SVN")` for anything else. `FakeSvnAdapter` answers from its recorded `commits` and can be told to fail.
- `app/integration/svn_cli.py` (extended): `CliSvnAdapter.read_file` runs `svn cat -r <N> <url>@<N>` with the existing settings and credential handling, reading the output as **bytes**. The existing runner decodes output as UTF-8 text, which would corrupt `.xlsx` and `.docx` files, so `read_file` gets a second runner: the same command flags (`--non-interactive`, `--no-auth-cache`), timeout, and credential handling, with the password sent on stdin as UTF-8 bytes and never on the command line (section 8.2.6). Only stderr is decoded, with undecodable bytes replaced, to match error codes; stdout is returned untouched (POST-1). "Not found" is the existing `_NOT_FOUND` codes plus `E160006` ("No such revision", a Revision above the head), for `read_file` only, so a bad Revision is not reported as an outage (section 8.2.1). The sandbox contract test pins the codes it observes, as for the commit.
- `app/cls/export.py` (extended): `ExportService.read_file(reviewId, name, revision)` first checks the package's Jira Ticket key with the export's own key check (`_ticket_key_problem`); a key that fails it has no allowed names, so the answer is `404 EXPORT_FILE_NOT_FOUND` with no SVN call, and the read never leaves `reviews/` (`SI-svn-write`). It then builds the package's export file names with the same naming the export uses. It refuses any other name, then reads `reviews/<ticket>/<name>` at the Revision. It logs one line per download: review id, file name, Revision, and outcome code, never the content (section 8.2.7).
- `app/cls/router.py` (extended): the download route below. It returns the file itself, not the envelope. The name is declared as a path parameter (`{name:path}`), so a name holding `/` or `..` still reaches the service's allowlist and gets `EXPORT_FILE_NOT_FOUND`, not the router's generic `404 NOT_FOUND`.
- Frontend `src/cls/exportArtifacts.ts` (extended): `downloadFile(reviewId, name, revision, fetch?)` fetches the file. On success it returns the file as a Blob. On failure it reads the error envelope with the trunk's `parseEnvelope` and returns the `ApiError`; a rejected fetch gives `API_UNREACHABLE`. Download errors use their own message map, `downloadMessage`, which extends the export's messages, overrides `SVN_UNAVAILABLE`, and adds `EXPORT_FILE_NOT_FOUND` (Error messages table), so a failed download never says "nothing was exported" after a confirmed export.
- Frontend `src/cls/ExportPanel.tsx` (extended): each file name in the export result becomes a control that calls `downloadFile` with the result's Revision. The control saves the Blob under the file's name through a temporary object URL. On failure it shows the message under the file list.

Sandbox, under `sandbox/`:

- `templates/create_templates.py` and `templates/README.md` (new): write synthetic look-alike templates to a folder outside the repository and print the two paths to set. They have the client's structure: the same tabs (a field-and-check overview tab and `Review Data - <Platform>` tabs), the A1–A3 labels, two-row headers merged per column, the `Compliance Check` group over ten named checks in H5:Q6, the Y/N/N/A dropdown on H7:Q500, header formatting, column widths, and frozen panes; and the Review Record's title and its summary, dates, participants, review-materials, and findings sections, holding the three labels the Field mapping looks up. All text is the team's own wording, and every name is a stand-in. Reason: a bare template does not show what the export produces, or whether filling keeps the template's merges, validation, and formatting. Safeguard (`CO-public-repository`): the wording is written by the team and confirmed line by line by Oleh Zubariev, who has seen the client's templates, before the pull request merges; the list to confirm is in that pull request. Synthetic Data only (`CO-sandbox-development`). (Changed after this design merged, during the build: it replaces bare templates with `Check 1` to `Check 10` and no help sheets.)

Frontend, under `frontend/`:

- `src/cls/exportArtifacts.ts` (new): `exportArtifacts(reviewId)` through the trunk's `request`; `canExport(pkg)`; the area's error messages for `messageFor`.
- `src/cls/ExportPanel.tsx` (new): the **Export to SVN** button, enabled only when `canExport` is true (a convenience; section 8.2.5), and the result: SVN folder link, Revision, and file names.
- `src/rev/ReviewPackagePage.tsx` (reused, extended): renders `ExportPanel` below the Assemble controls, passing an `onReload` callback that the panel calls after `REVIEW_PACKAGE_NOT_EXPORTABLE`.
- Tests: `src/cls/exportArtifacts.test.ts` (new).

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

## API contract

_[One row per endpoint. **This section is never dropped.** Use the error shape section 8.2 fixes.]_

The Caller column describes permissions when `SEC-authenticated-access` lands. Until then the route runs on a developer's machine with Synthetic Data. All responses use the section 8.2.3 envelope: `{"data": …}` or `{"error": {"code", "message", "source"}}`.

| Endpoint or job | Caller (who may) | Request | Success | Errors, by extension |
|---|---|---|---|---|
| `POST /api/v1/review-packages/{reviewId}/export` | The package's authenticated Author (`OI-48`, provisional) | None | `200`, only after SVN confirms the commit (4a2): `folder` (`reviews/<ticket>`), `folder_link` (the folder's repository link), `revision` (the commit's Revision), `files` (file names in commit order: checklist, record, then Diffs in Platform-then-Category order) | Unknown id: `404 REVIEW_PACKAGE_NOT_FOUND`. 2a, status not "Materials assembled": `409 REVIEW_PACKAGE_NOT_EXPORTABLE`, message naming the status. 2a, not the Author, once sign-in lands: `403`; unauthenticated `401`. 2b: `503 EXPORT_TEMPLATE_UNAVAILABLE`, `source: null`, message naming the Review Checklist or Review Record template. 3a: `409 EXPORT_INCOMPLETE`, message naming the gap. 3b: `500 EXPORT_GENERATION_FAILED`. 4a, SVN did not answer: `503 SVN_UNAVAILABLE`, `source: "SVN"`. 4a, SVN refused: `502 SVN_COMMIT_FAILED`, `source: "SVN"`. No error leaves a partial commit, because the commit is one atomic operation |
| `GET /api/v1/review-packages/{reviewId}/export/files/{name}?revision=<N>` (step 5; amended 2026-12-05) | Same as export: whatever sign-in protects `/api/v1`, and the per-Author check when `OI-48` is enforced | `name`: one of the file names this package's export produces (checklist, record, or a Diff), URL-encoded. `revision`: a positive integer, the `revision` from the export's `200` | `200` with the file itself, not the envelope (section 8.2.3, as amended). `Content-Type` by extension: `.xlsx` and `.docx` their Office types, `.diff` `text/plain; charset=utf-8`. `Content-Disposition: attachment` with the file name, in the RFC 5987 form as well, because the checklist name has spaces | Unknown id: `404 REVIEW_PACKAGE_NOT_FOUND`. Name not one of this package's export files, or not in SVN at that Revision: `404 EXPORT_FILE_NOT_FOUND`. `revision` missing or not a positive integer: `422 VALIDATION_FAILED`. SVN did not answer: `503 SVN_UNAVAILABLE`, `source: "SVN"`. Errors keep the envelope |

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

These rows live in `src/cls/exportArtifacts.ts`; the shared codes and the fallback stay in the trunk's `src/errors.ts`.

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

**Files and names.** Names are deterministic per Jira Ticket, so a repeat export replaces the same files (`OI-64`).

- Review Checklist: `<ticket> Review Checklist.xlsx` (provisional, `OI-66`).
- Review Record: `<prefix>-RR-<ticket>.docx`, where `<prefix>` is `REVVIEW_EXPORT_PREFIX`.
- Diffs: `<ticket>-<platform>-<category>.diff`, one per Diff (`BR-review-nine-parts`), holding the stored SVN-generated diff text unchanged (`BR-svn-diff-required`), encoded as UTF-8. The SVN adapter already decodes diffs as UTF-8, so a Diff that reached the package round-trips unchanged; a non-UTF-8 source file already fails at assembly, not here.
- The export root `reviews` is fixed, not a setting, because the use case names it. The `.xlsx` and `.docx` files get no `svn:mime-type` property; SVN detects them as binary.

## Key decisions

_[Only the decisions a reader could not recover from the code. **Each one names what you chose, what you rejected, and why.**]_

**One atomic commit with `svnmucc` (POST-1, 4a2).** `svnmucc` creates the folder if needed, adds or replaces every file, and commits once, with no working copy. Rejected: a temporary working copy (`checkout`, `add`, `commit`), which takes more steps and disk for the same result. Rejected: `svn import`, which refuses files that already exist, so a repeat export would fail (`OI-64`).

**Templates come only from configured paths; synthetic templates come from a sandbox script.** Rejected: building look-alike templates in code when no path is set. A misconfigured server would then quietly export synthetic documents instead of reporting 2b, breaking `BR-review-package-exportable`. Rejected: committing templates to the repository, because the client's files are confidential and the repository may be public (`CO-public-repository`).

**Export reads the stored Review Package and does not re-read SVN or Jenkins.** The documents carry the evidence the participants saw (POST-2), and the commit is the only external call. Rejected: a fresh read at export time, which could put different evidence in the record than was reviewed and adds two more outage paths.

**"SVN did not answer" and "SVN refused" are separate errors (4a1, "as applicable").** `IntegrationRefused` covers an SVN that answered with an authorization or lock error. Rejected: `SVN_UNAVAILABLE` for both, which would tell the Author to retry when the fix is the account's access.

**Only "Materials assembled" is exportable (`OI-40`, provisional).** The provisional answer reads "Materials assembled or later". "Pending build validation" is a sibling state, not a later one, and has no preselected Jenkins Build for B3. Rejected: also exporting it with B3 marked as having no build. Later states, such as closure, join the list when they exist.

**Export has its own `cls` module and route.** Rejected: adding the route to the `rev` router. Export and Review Preparation are separate components (section 5.2), and a separate module avoids colliding with PR #65.

**A lost commit response reports a failure even if SVN committed.** Accepted, because a repeat export replaces the same files (`OI-64`), so retrying is safe. Rejected: querying SVN afterwards to discover the commit, which needs a second write-side protocol for a rare case.

**Downloads read the file back from SVN at the export's Revision (step 5, POST-1; amended 2026-12-05).** The Author opens exactly what was committed, and a later export cannot change what an earlier result opens. Rejected: returning the files inside the export's response, because base64 enlarges them by a third and says nothing about what SVN holds. Rejected: keeping the generated bytes in memory after export, because that copy is not the committed one, a restart loses it, and it is a second store of artifacts (sections 8.2.7 and 8.2.8).

**Only this package's export file names can be downloaded.** The server builds the allowed names from the package with the export's own naming, so the route can read only the files that export produces under `reviews/<ticket>/`. Rejected: any name in the folder, which would need its own path guard and widens what the route can read.

**The browser fetches the file and saves it, rather than following a plain download link.** A failure then shows the panel's message, instead of saving a JSON error under the name `TKT-1001 Review Checklist.xlsx`, and the download keeps working if sign-in sends a header rather than a cookie. Rejected: a plain `<a href download>` link, which is simpler but has both of those failures.

**A download returns the file, not the envelope.** Rejected: base64 inside `{"data": …}`, which the browser must decode before saving and which enlarges the file by a third. Errors still use the envelope, so the panel reads them the same way as the export's.

**Implementation rules** (to keep from guessing):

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

One change: `ReviewPackage` gains `created_at` (UTC, `None` for a package seeded at startup), set by `ReviewCreationService` from its replaceable clock, for the Review Record's Date opened (added during the build; `design/rev.md`'s data model does not show it yet). Otherwise export reads the stored Review Package and persists nothing; the SVN commit, with its Revision, is the durable record of the export. When auditing lands (POST-3), the export Audit Event reuses the in-memory `AuditEvent` and replaceable clock that PR #65 adds for review creation; no second audit model is designed here. The download amendment stores nothing: every download is read from SVN.

## Reuse & cross-cutting

_[Which existing services, components, and conventions this area uses rather than rebuilding.]_

- Error handling: section 8.2.1, one translation in `backend/app/errors.py`; `IntegrationUnavailable("SVN")` already becomes `503 SVN_UNAVAILABLE`.
- API conventions: section 8.2.3, the envelope; the route sits under `/api/v1/review-packages/{reviewId}` beside `assembly`.
- Code conventions: section 8.2.4. The area lives in `app/cls/`, and SVN is reached only through `app/integration/`.
- Validation: section 8.2.5. The server's eligibility and 3a checks are authoritative; the disabled Export button is a convenience.
- Configuration and secrets: section 8.2.6. Template paths and the prefix are settings; SVN credentials are the adapter's existing environment settings. The production SVN account must be able to write (`SI-svn-write`, `OI-65`).
- Logging: section 8.2.7. One line per export with the request id, review id, outcome, and code; never document or diff content.
- Persistence and concurrency: section 8.2.8. Nothing is persisted; the one-at-a-time lock prevents interleaved commits.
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
| Download, bad Revision | integration | A missing `revision`, `0`, `-1`, and `abc` give `422 VALIDATION_FAILED` |
| Download, SVN did not answer | integration | An SVN fake failing `read_file` gives `503 SVN_UNAVAILABLE` with `source: "SVN"` |
| Download, unknown package | integration | `404 REVIEW_PACKAGE_NOT_FOUND` |
| Download, unsafe Jira Ticket key | integration | A package whose key is `..` or holds `/` gives `404 EXPORT_FILE_NOT_FOUND`; the fake received no `read_file` |
| Download, the CLI read | contract test against the local SVN sandbox, skipped when `svn` is absent | After a sandbox export, `read_file` of the `.xlsx` returns bytes identical to those committed; a path that does not exist, and a Revision above the head, return `None`; the password never appears in the command line |
| Page: download | unit (Vitest) | `downloadFile` requests the right URL, with the name URL-encoded, and returns the Blob on `200`; returns the envelope's error on `404` and `503`, and `API_UNREACHABLE` on a rejected fetch. `downloadMessage` gives the two download rows, and the export's rows for every other code. Saving the Blob is checked manually, because there is no DOM test library |
| `FR-EXPORT-legacy-format` verification | manual, end to end | Against the sandbox with the synthetic templates: export a package, then open both files in Excel and Word and see the Diffs in the same SVN Revision. Recorded in the pull request under How it was verified |

## Changes to the architecture-of-record

_[List each change to the architecture-of-record in one line, or "None".]_

- Section 8.2.3 (download amendment, 2026-12-05): a file download returns the file itself on success, as an attachment; its errors keep the envelope. Shown in `backend/app/cls/router.py`.

Otherwise none. Export, the Integration Gateway, and the Artifact Store are already in section 5.2. The SVN adapter's new write operation is a specification change instead: `SI-svn-write` and the amended `DE-svn-interface`, made on this branch.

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
- **Out of scope for v1.0.0:** exporting from any other status, choosing a different build than the preselected one, filling Review Record fields beyond the three above, removing files from the SVN folder, and auditing.

---

## Working this document with your agent

_[Delegate: drafting the diagrams; listing the existing files a class should extend; filling the contract rows; proposing the test row for each extension; checking that every identifier this document cites exists._

_Keep human: which side of the "would a wrong guess break something" line each detail falls on; every key decision; and the approval, which is a teammate's review of the pull request._

_**The specific failure to watch for: scope that nobody asked for.** Read the sequence labels: every interaction should name the use case step it implements.]_

---

## The questions test (before you open the pull request)

_[Start a **fresh** agent session in plan mode. Give it only the use case, the business rules it cites, the architecture-of-record's section 8, and this document, and ask:_

> _List every point you would still have to guess to implement `UC-CLS-export-review-artifacts`. For each, say what you would guess and whether a wrong guess could violate a requirement. Do not write code._

_For each item, either fix this document or keep the guess with one line saying why a wrong guess breaks no requirement. Paste the list into the pull request description under How it was verified, inside a collapsed `<details><summary>Questions test</summary> … </details>` block.]_
