# Review Assessment Design

**Project:** RevView/OMNI
**Team:** Team 8
**Area:** `UC-ASS`

> **Realizes:** [`UC-ASS-assess-review-section`](../requirements/use-cases.md#uc-ass-assess-review-section-assess-a-review-section) (main success scenario; extensions 3a, 4a, 5a); [`UC-ASS-record-findings`](../requirements/use-cases.md#uc-ass-record-findings-record-review-findings) (main success scenario; extensions 2a, 3a, 5a); and the section-assessment and finding parts of `FR-AUDIT-action-log`. Neither use case cites an `FR-*` of its own; `FR-AUDIT-action-log` is the one that names section assessment.
> **Depends on:** `BR-reviewer-assessment-based-on-checklist`, `BR-ai-human-override`, `BR-diff-checklist-match` ([business rules](../requirements/business-rules.md)); `SEC-authenticated-access`, `SEC-role-based-review-access`, `CO-export-format-preserved`, `FR-AUDIT-action-log` ([specification](../requirements/software-requirements-specification.md)); [architecture-of-record](architectural-design.md) sections 5.2, 8.1, and 8.2.1–8.2.10; the stored Review Package of [design/rev.md](rev.md); the Review Checklist template setting of [design/cls.md](cls.md); the "Notified" status of `UC-NOT-notify-reviewers`, whose value this area adds ahead of that use case (see Key decisions)
> **See:** [use cases](../requirements/use-cases.md), [specification](../requirements/software-requirements-specification.md), [architecture-of-record](architectural-design.md), [glossary](../requirements/project-glossary.md), [open issues](../requirements/OPEN-ISSUES.md)
> **Designed against:** `cd0d52f` (`main`, merged PR #65). The checklist template is read through `TemplateStore` (`app/cls/templates.py`), which exists only in open [PR #70](https://github.com/olehzu/RevView-OMNI/pull/70).
> **Build order:** PR #70 (merged) → PR #71 → `SEC-authenticated-access` for real roles → this design. `UC-NOT-notify-reviewers` is not needed first: this build adds the "Notified" value and seeds a package in it. Release: `Spring` ([traceability](../traceability.md)).

---

_**How to use this template.** Copy it to `docs/design/<area>.md`, named for the lowercase area code (`ord.md` for `UC-ORD-*`). Instructions appear in italic square brackets; leave them in place until the document is stable, because the agent reads them on every later pass. The full worked example is Project Pulse's [`not.md`](https://github.com/Washingtonwei/project-pulse/blob/main/docs/design/not.md); read it for the shape, not for the answers._

_**What this document is.** The **design-of-record** for one use case area: how the code will realize its use cases, written **before** the code and approved before anyone builds from it. It is the last document your agent reads before it writes code, so anything it leaves out, the agent invents._

_**What it is not.** A copy of your use cases. It **cites** `UC-*`, `FR-*`, and `BR-*` by identifier and never restates what the system shall do; it says only how._

_**One document per area, not per use case.** The overview, the class diagram, and the data model are **revised in place**. The sequence diagrams, the API contract rows, and the test rows are **appended**, one set per use case. Never add a `## UC-…` section that repeats the whole skeleton._

_**How much to write.** Pin down what a wrong guess would break: a requirement, a business rule, a quality attribute, or the contract between two parts of your team. Leave the rest for the agent to derive while it builds._

---

## Overview

_[One paragraph: what this area does, which components of the architecture-of-record it lives in, and what it reads from or calls in other areas.]_

Review Assessment lets a Reviewer assess a "Notified" Review Package one Review Section at a time, and record findings against it. It is the `ASS` area's Review Assessment component ([architecture section 5.2](architectural-design.md#52-use-case-areas-and-components)). It reads the stored Review Package from Review Preparation's repository ([design/rev.md](rev.md)) and the Checklist Items from the configured Review Checklist template through Export's `TemplateStore` ([design/cls.md](cls.md)). It calls no external system: every piece of evidence it shows was stored at assembly.

**What a Review Section is.** One Platform tab of the single Review Checklist (`OI-45`, provisional for Spring; design/rev.md already reads it this way). Within a section, the Reviewer fills the template's grid: for each Changed File in that tab, a Y, N, or N/A answer to each Checklist Item and a Reviewer comment. The Reviewer then gives the section one result: `pass`, `fail`, `needs follow-up`, or `deferred`. Y, N, and N/A are the template's spelling of the glossary's Compliance Results Compliant, Not compliant, and Not applicable.

**What a finding is.** A Review Comment (glossary) that a Reviewer records against a section, optionally tied to a Checklist Item, a Changed File, and a line. The use cases call it a "finding"; the glossary lists Finding as its synonym. The package's Author may concur with or dispute a finding.

**Progress and follow-up are derived.** Review progress and "needs follow-up" are computed from the stored assessments and findings each time they are read. No package status is added.

**AI.** Nothing in this area generates suggestions, so every Compliance Result and finding is entered by a person. `BR-ai-human-override` holds without extra code; any later AI suggestion must arrive as a proposal a Reviewer approves or overrides.

**Local boundary.** Like rev.md and cls.md, the slice runs on a developer's machine with Synthetic Data, the in-memory repository, and a server-configured synthetic Reviewer (`Synthetic Reviewer`) beside the synthetic Author. Roles are enforced when `SEC-authenticated-access` lands.

## Components & classes

_[One class diagram for the whole area, and one line per class or file saying what it does and whether it is **new** or **reused**. If the repository has no code for this area yet, list the files you expect the agent to create and mark them all new.]_

```mermaid
classDiagram
    direction LR
    class AssessmentRouter {
        <<new>>
        +listSections(reviewId) Response
        +getSection(reviewId, platform) Response
        +putAssessment(reviewId, platform, request) Response
        +listFindings(reviewId, platform?) Response
        +createFinding(reviewId, request) Response
        +editFinding(reviewId, findingId, request) Response
        +putAuthorResponse(reviewId, findingId, request) Response
    }
    class AssessmentService {
        <<new>>
        +sections(reviewId) List~SectionProgress~
        +section(reviewId, platform, reviewer) SectionView
        +save(reviewId, platform, reviewer, request) SectionAssessment
    }
    class FindingService {
        <<new>>
        +list(reviewId, platform?) List~ReviewComment~
        +create(reviewId, reviewer, request) ReviewComment
        +edit(reviewId, findingId, reviewer, request) ReviewComment
        +respond(reviewId, findingId, author, request) ReviewComment
    }
    class ChecklistCriteria {
        <<new>>
        +items(platform) List~str~
    }
    class TemplateStore {
        <<reused, from PR 70>>
        +checklist() Workbook
    }
    class ReviewPackageRepository {
        <<reused, extended>>
        +get(reviewId) ReviewPackage
        +assessments(reviewId) List~SectionAssessment~
        +save_assessment(assessment, event, expectedVersion) bool
        +comments(reviewId) List~ReviewComment~
        +create_comment(draft, makeEvent, openStatus, matches?) CommentCreated
        +save_comment(comment, event, expectedVersion) bool
    }
    class SectionAssessment { <<new>> }
    class FileAssessment { <<new>> }
    class ReviewComment { <<new>> }
    class AuditEvent { <<reused>> }
    AssessmentRouter --> AssessmentService
    AssessmentRouter --> FindingService
    AssessmentService --> ReviewPackageRepository
    AssessmentService --> ChecklistCriteria
    FindingService --> ReviewPackageRepository
    FindingService --> ChecklistCriteria
    ChecklistCriteria --> TemplateStore
    SectionAssessment "1" --> "*" FileAssessment
    ReviewPackageRepository --> SectionAssessment
    ReviewPackageRepository --> ReviewComment
    ReviewPackageRepository --> AuditEvent
```

Backend, under `backend/`:

- `app/ass/router.py` (new): the endpoints below; registered in `app/main.py` (reused, extended). Request-shape checks at the boundary; authoritative validation in the services (section 8.2.5).
- `app/ass/assessment.py` (new): `AssessmentService`. Checks PRE-1 and PRE-2, builds the section view (Checklist Items, Changed Files, Diffs, preselected build, and the 3a1 alerts), validates the grid and result (5a), derives progress, and saves the assessment with its Audit Event.
- `app/ass/findings.py` (new): `FindingService`. Validates a finding's references, detects a possible duplicate (3a), edits or merges, records the Author Response (5a), and saves each change with its Audit Event.
- `app/ass/criteria.py` (new): `ChecklistCriteria`. Reads each Platform tab's Checklist Item names from the template opened by `TemplateStore` (see Key decisions for the lookup).
- `app/ass/models.py` (new): `SectionAssessment`, `FileAssessment`, `ComplianceAnswer` (`Y`, `N`, `N/A`), `SectionResult` (`pass`, `fail`, `needs follow-up`, `deferred`), `ReviewComment`, `ResolutionStatus` (`open`, `concurred`, `disputed`), `AuthorPosition` (`concur`, `dispute`), and the response models.
- `app/ass/identity.py` (new): the server-configured synthetic Reviewer identity, used until the Identity component supplies the authenticated principal.
- `app/rev/repository.py` (reused, extended): assessment and Review Comment storage beside the packages, with `save_assessment`, `create_comment`, and `save_comment` inserting the record and its Audit Event under the existing lock and refusing a stale version; `create_comment` also numbers the finding and runs the 3a duplicate check in that lock hold.
- `app/rev/models.py` (reused, extended): `ReviewPackage`, `AuditEvent`. `ReviewPackageStatus` gains "Notified", spelled as `UC-NOT-notify-reviewers` spells it. Nothing in this area moves a package into it; that transition stays with `UC-NOT-notify-reviewers`.
- `app/rev/fixtures.py` and `app/rev/router.py` (reused, extended): seed one more Synthetic Data Review Package at startup, already "Notified", with Diffs on two Platforms, a Review Checklist with those two tabs, and a preselected Jenkins Build. It is the only way to reach assessment in the browser until `UC-NOT-notify-reviewers` is built (see Key decisions).
- `app/rev/clock.py` (reused): the replaceable UTC clock for `updated_at_utc`, `created_at_utc`, and Audit Events.
- `app/cls/templates.py` (reused from PR #70): `TemplateStore.checklist()`. `ChecklistCriteria` adds no second template setting.
- `app/errors.py` (reused): the existing envelope; the new codes are raised as application errors through it.
- Tests: `tests/test_ass_assessment.py`, `tests/test_ass_findings.py`, `tests/test_ass_criteria.py` (new).

Frontend, under `frontend/`:

- `src/ass/assessment.ts` (new): API calls through the trunk's `request`; grid helpers (which answers are missing, the progress label); the assessment error messages for `messageFor`.
- `src/ass/findings.ts` (new): the finding API calls, the 2a prompt and 3a duplicate helpers, and the finding error messages, which extend the assessment ones.
- `src/ass/SectionAssessmentPage.tsx` (new): the section view, the grid, the result and reason, and the 3a1 alerts; it renders `FindingsPanel` below them.
- `src/ass/FindingsPanel.tsx` (new): the section's findings, the finding form with the 2a prompt and the 3a duplicate choice, and the Author's concur/dispute form.
- `src/rev/ReviewPackagePage.tsx` (reused, extended): lists the Review Sections with progress and "needs follow-up", with an Assess button per section that switches to `SectionAssessmentPage` by local state (no router, as rev.md decides).
- Tests: `src/ass/assessment.test.ts` and `src/ass/findings.test.ts` (new). No new packages.

## Sequence

_[One sequence diagram per use case for its main success scenario. **Label each interaction with the use case step it implements.** Use `alt` blocks for extensions.]_

### UC-ASS-assess-review-section: assessing one Review Section

```mermaid
sequenceDiagram
    actor Rv as Reviewer
    participant P as ReviewPackagePage / SectionAssessmentPage
    participant API as AssessmentRouter
    participant S as AssessmentService
    participant C as ChecklistCriteria
    participant DB as ReviewPackageRepository
    Rv->>P: open the Review Package (step 1)
    P->>API: GET /review-packages/{id}/review-sections (step 1)
    API->>S: sections(id) (step 1)
    S->>DB: get(id), assessments(id), comments(id) (step 1)
    S-->>P: 200, one entry per Platform tab with progress and needs_follow_up (step 1)
    Rv->>P: Assess a section (step 1)
    P->>API: GET /review-packages/{id}/review-sections/{platform} (step 2)
    API->>S: section(id, platform, reviewer) (step 2)
    S->>DB: get(id) (step 2)
    S->>C: items(platform) (step 2)
    alt template unavailable or its labels not found (PRE-3)
        C-->>S: TemplateUnavailable (PRE-3)
        S-->>P: 503 REVIEW_TEMPLATE_UNAVAILABLE (PRE-3)
    else Checklist Items read
        C-->>S: Checklist Item names (step 2)
        S-->>P: 200, items, Changed Files, Diffs, preselected build, alerts, the Reviewer's assessment and version (step 2)
        opt alerts not empty (3a)
            P-->>Rv: show what is missing or unavailable (step 3a1)
            Rv-->>Rv: tell the Author or ask for a correction, outside the system (step 3a2)
        end
        Rv->>P: answer Y / N / N/A per file and item, add comments, choose a result (steps 3-4)
        P->>API: PUT .../review-sections/{platform}/assessment (step 4)
        API->>S: save(id, platform, reviewer, request) (step 5)
        S->>DB: get(id), must be "Notified" (PRE-2)
        alt not "Notified" (PRE-2)
            S-->>P: 409 REVIEW_NOT_OPEN_FOR_ASSESSMENT (PRE-2)
        else a final result over a grid with gaps (5a)
            S->>DB: save_assessment(grid as entered, result null, Audit Event, version) (step 5a1)
            S-->>P: 200, saved as in progress, gaps naming the files and items (step 5a1)
            Rv->>P: complete the entries, or choose deferred with a reason (step 5a2)
        else a path, item, or answer not in the section
            S-->>P: 422 ASSESSMENT_INVALID (step 4)
        else version stale (8.2.8)
            S-->>P: 409 ASSESSMENT_STALE (step 5)
        else valid
            S->>DB: save_assessment(assessment, Audit Event, version) (step 5)
            S-->>P: 200, saved assessment and new progress (step 5)
            opt result fail or needs follow-up (4a)
                P-->>Rv: the review now shows needs follow-up, offer Record finding (steps 4a1-4a2)
            end
        end
    end
    Rv->>P: back to the section list, Assess another section (step 6)
```

The section list and section view are reads, so they are allowed in any status; only saving checks PRE-2. A save with no result, or with `deferred`, leaves the section unresolved in progress (5a1); preventing closure on it is `UC-CLS-close-review` 2a.

### UC-ASS-record-findings: recording a finding

```mermaid
sequenceDiagram
    actor Rv as Reviewer
    actor Au as Author
    participant P as SectionAssessmentPage
    participant API as AssessmentRouter
    participant F as FindingService
    participant DB as ReviewPackageRepository
    Rv->>P: Record finding in a section (step 1)
    P-->>Rv: ask for Checklist Item, file, line, and description (step 2)
    opt no file or line given (2a)
        P-->>Rv: prompt to add as much traceable evidence as possible, saving still allowed (steps 2a1-2a2)
    end
    Rv->>P: enter description and references (step 3)
    P->>API: POST /review-packages/{id}/findings (step 3)
    API->>F: create(id, reviewer, request) (step 4)
    F->>DB: get(id), must be "Notified" (PRE-1)
    alt not "Notified"
        F-->>P: 409 REVIEW_NOT_OPEN_FOR_ASSESSMENT (PRE-1)
    else invalid references or empty description
        F-->>P: 422 FINDING_INVALID (steps 2-3)
    else create_comment, under the lock: not "Notified" any more
        F-->>P: 409 REVIEW_NOT_OPEN_FOR_ASSESSMENT (PRE-1)
    else create_comment, under the lock: an open finding matches and confirm_new is not set (3a)
        F-->>P: 409 FINDING_POSSIBLE_DUPLICATE listing the matches (step 3a1)
        alt Reviewer merges into the existing finding
            Rv->>P: edit the existing finding (step 3a2)
            P->>API: PATCH /review-packages/{id}/findings/{findingId} (step 3a2)
            API->>F: edit(...), save_comment with Audit Event (step 3a2)
            F-->>P: 200, the merged finding (step 3a2)
        else Reviewer keeps it separate
            P->>API: POST again with confirm_new true (step 3a2)
        end
    else valid
        F->>DB: create_comment(finding, status open, Audit Event), numbered F-n under the lock (step 4)
        F-->>P: 201, the finding (step 4)
        P-->>Rv: the review shows needs follow-up (step 5)
    end
    opt Author concurs or disputes (5a)
        Au->>P: open the finding, choose concur or dispute, write a response (step 5a)
        P->>API: PUT /review-packages/{id}/findings/{findingId}/author-response (step 5a)
        API->>F: respond(id, findingId, author, request) (step 5a)
        F->>DB: save_comment(status concurred or disputed, Audit Event) (step 5a1)
        F-->>P: 200, the finding with its disposition, still listed (step 5a1)
        P-->>Au: a disputed finding keeps the review needing follow-up (step 5a2)
    end
```

Step 4's "associates it with the review package and selected section" is the finding's `review_id` and `platform`. Step 5's "marks the review as requiring author follow-up" is the derived `needs_follow_up`, true while any finding is `open` or `disputed`.

## API contract

_[One row per endpoint. **This section is never dropped.** Use the error shape section 8.2 fixes.]_

The Caller column describes permissions when `SEC-authenticated-access` lands; until then every route runs on a developer's machine with Synthetic Data, the synthetic Reviewer as the Reviewer, and the synthetic Author as the Author. All responses use the section 8.2.3 envelope: `{"data": …}` or `{"error": {"code", "message", "source"}}`; `source` is `null` for every code in this area, since no external system is called. Every route also gives `404 REVIEW_PACKAGE_NOT_FOUND` for an unknown review id, and `401`/`403` once sign-in lands.

| Endpoint | Caller (who may) | Request | Success | Errors, by extension |
|---|---|---|---|---|
| `GET /api/v1/review-packages/{reviewId}/review-sections` | A participant: the package's Author, an assigned Reviewer, or the Moderator (`SEC-role-based-review-access`) | None | `200`: `sections`, one per tab of the package's Review Checklist in shared, alpha, beta order, each with `platform` and `assessments`: one entry per Reviewer who has saved, with `reviewer_identity`, `state` (`in progress`, `deferred`, or the result), `answered`, and `total` (answers over files × items). A section with no entries is unassessed. No combined section state is given until `OI-67` settles sign-off. Also the package's `needs_follow_up` | `503 REVIEW_TEMPLATE_UNAVAILABLE` when the totals cannot be counted |
| `GET /api/v1/review-packages/{reviewId}/review-sections/{platform}` | A participant | None | `200`: `platform`, `status` (the package's, so the page can say why saving is closed), `checklist_items` (names, in template order), `changed_files` (path, Revision, repository link, last author; the tab's files), `diffs` (the tab's Diffs), `preselected_build` and `preselected_build_summary` (that Jenkins Build, or `null`), `alerts` (3a1), the caller's own `assessment` (or `null`) with its `version` (`0` when there is none) and `gaps` (its unanswered file × item pairs; every pair when there is none), and `assessments`, every Reviewer's saved assessment, read-only (POST-2; the Author and Moderator "may view") | `404 REVIEW_SECTION_NOT_FOUND` (no Review Checklist, or no tab for that Platform). PRE-3: `503 REVIEW_TEMPLATE_UNAVAILABLE` |
| `PUT /api/v1/review-packages/{reviewId}/review-sections/{platform}/assessment` | An assigned Reviewer, for their own assessment only; the Author may not edit (Associated Information) | `files`: list of `path`, `answers` (Checklist Item name → `Y`, `N`, or `N/A`; an item may be absent), `comment` (optional); `result` (`pass`, `fail`, `needs follow-up`, `deferred`, or `null`); `reason` (required for `deferred`); `version` (`0` for a first save) | `200`: `assessment` (the saved assessment with its new `version`, `reviewer_identity`, `updated_at_utc`), `progress` (`state`, `answered`, `total`), `gaps` (the file × item pairs still unanswered, each `{"path", "checklist_item"}`), and `result_applied`, which is `true` unless 5a1 applies. 5a1: when `result` is `pass`, `fail`, or `needs follow-up` but `gaps` is not empty, the grid is saved as entered with `result` `null`, `result_applied` is `false`, and the section stays `in progress` | PRE-2: `409 REVIEW_NOT_OPEN_FOR_ASSESSMENT`, naming the status. `422 ASSESSMENT_INVALID`: a path not in the tab, an item not in the tab's Checklist Items, an answer outside `Y`/`N`/`N/A`, a duplicate path, an item answered twice for one file, a `result` outside the four values, or `deferred` without a reason. Item names match ignoring case and are stored as the template spells them. `409 ASSESSMENT_STALE`: `version` is not the stored one. `404 REVIEW_SECTION_NOT_FOUND`. `503 REVIEW_TEMPLATE_UNAVAILABLE` |
| `GET /api/v1/review-packages/{reviewId}/findings` | A participant | Optional query `platform` | `200`: `findings`, ordered by id | `404 REVIEW_SECTION_NOT_FOUND` for an unknown `platform` |
| `POST /api/v1/review-packages/{reviewId}/findings` | An assigned Reviewer | `platform`, `description`, optional `checklist_item`, `file_path`, `line`, `confirm_new` (default `false`) | `201`: the finding with `finding_id` `F-<n>` (next number within the review), `reviewer_identity`, `resolution_status` `open`, `version` `1`, `created_at_utc` | PRE-1: `409 REVIEW_NOT_OPEN_FOR_ASSESSMENT`. `422 FINDING_INVALID`: blank description, `line` without `file_path`, a `file_path` not in the section's tab, or a `checklist_item` not in its Checklist Items. 3a: `409 FINDING_POSSIBLE_DUPLICATE`, with the matching findings in `message` by id; nothing saved. `404 REVIEW_SECTION_NOT_FOUND`. `503 REVIEW_TEMPLATE_UNAVAILABLE` when a `checklist_item` cannot be checked |
| `PATCH /api/v1/review-packages/{reviewId}/findings/{findingId}` | The Reviewer who recorded the finding | Any of `description`, `checklist_item`, `file_path`, `line`; `version` | `200`: the edited finding (3a2's merge or edit), new `version` | `409 REVIEW_NOT_OPEN_FOR_ASSESSMENT`. `409 FINDING_NOT_OPEN`: the Author has already responded, so the wording they answered cannot change. `422 FINDING_INVALID` as above; an explicit `null` clears an optional field, and clearing `file_path` while `line` is set is invalid. `409 FINDING_STALE`. `404 FINDING_NOT_FOUND`. Another Reviewer: `403` once sign-in lands |
| `PUT /api/v1/review-packages/{reviewId}/findings/{findingId}/author-response` | The package's Author | `position` (`concur` or `dispute`), `text`, `version` | `200`: the finding with `author_position`, `author_response_text`, `resolution_status` `concurred` or `disputed`, new `version`; it stays in the findings list (5a1) | `409 REVIEW_NOT_OPEN_FOR_ASSESSMENT`. `422 FINDING_INVALID`: missing or unknown `position`, or blank `text`. `409 FINDING_STALE`. `404 FINDING_NOT_FOUND`. Not the Author: `403` once sign-in lands |

**Example section view** (Synthetic Data, before any save):

```json
{
  "data": {
    "platform": "shared",
    "checklist_items": ["Traces to ticket", "Does what is asked"],
    "changed_files": [
      {
        "path": "tools/shared/branches/TKT-1001-timer-fix/src/timer.py",
        "revision": "1042",
        "repository_link": "https://svn.example.invalid/repo/tools/shared/branches/TKT-1001-timer-fix/src/timer.py?p=1042",
        "last_author": "j.rivera"
      }
    ],
    "diffs": [{ "platform": "shared", "category": "tools", "diff": "Index: …", "changed_files": [] }],
    "preselected_build": 57,
    "alerts": [],
    "assessment": null
  }
}
```

- `alerts` entries read `{"kind": …, "detail": …}`, with `kind` one of `missing_revision` (the package's `missing` list names a file in this tab), `svn_unavailable`, `jenkins_unavailable` (the stored evidence is not `available`), `no_build` (no preselected Jenkins Build), and `no_files` (the tab lists no Changed File). Alerts never block a save.
- A saved assessment reads `{"platform", "reviewer_identity", "result", "reason", "files": [{"path", "answers", "comment"}], "version", "updated_at_utc", "state"}`; `result` is the stored one and `state` says whether it still stands (template drift). `updated_at_utc` is the template's Review Date; the page shows it as a Central Time date (section 8.2.2).
- Section `state`: `unassessed` with no saved assessment; `in progress` with a saved assessment and `result` `null`; otherwise the result. Only `pass`, `fail`, and `needs follow-up` are resolved; `unassessed`, `in progress`, and `deferred` are unresolved (`BR-reviewer-assessment-based-on-checklist`).
- `needs_follow_up` is true when any Reviewer's section `state` is `fail` or `needs follow-up`, or any finding is `open` or `disputed`. It counts every Reviewer, whoever is asking, and every finding in the review. It reads the derived `state`, not the stored `result`, so it agrees with the section list: a `fail` that template drift now shows as `in progress` no longer counts until the Reviewer completes the new items, just as a 5a1 save does not count. Only the package's current tabs count; they cannot change once it is "Notified" (assembly runs only from "In preparation").
- Statuses, results, and positions are the strings above exactly; field names are snake_case; paths are the full repository paths used in the Diffs and checklist tabs (rev.md).

### Error messages

What the pages show for each code; the code is shown in small text under the message, as on the review package page.

| Code | Message shown | Then the page |
|---|---|---|
| `REVIEW_NOT_OPEN_FOR_ASSESSMENT` | This review is not open for assessment. It can be assessed once its Reviewers have been notified. | Reloads the section list, showing the status |
| `REVIEW_SECTION_NOT_FOUND` | This review has no Review Section for that Platform. | Returns to the section list |
| `REVIEW_TEMPLATE_UNAVAILABLE` | The Review Checklist template could not be read, so the checklist items cannot be shown. Ask the maintainer to check the template settings. | Nothing more |
| `ASSESSMENT_INVALID` | The assessment could not be saved: {the server's message}. | Keeps the form |
| `ASSESSMENT_STALE` | This assessment was changed elsewhere since you opened it. Reload it, then make your changes again. | Offers Reload; keeps the unsaved form until then |
| `FINDING_INVALID` | The finding could not be saved: {the server's message}. | Keeps the form |
| `FINDING_POSSIBLE_DUPLICATE` | This looks like an existing finding: {the server's message}. Edit that finding, or save this one as a separate finding. | Shows the matching findings with Edit, and Save as new |
| `FINDING_NOT_OPEN` | The Author has already responded to this finding, so it can no longer be edited. Record a new finding instead. | Reloads the findings |
| `FINDING_STALE` | This finding was changed elsewhere since you opened it. Reload it, then make your changes again. | Offers Reload |
| `FINDING_NOT_FOUND` | That finding no longer exists in this review. | Reloads the findings |
| `REVIEW_PACKAGE_NOT_FOUND` and the shared codes | As on the review package page (rev.md, Error messages). | As there |

The assessment rows live in `src/ass/assessment.ts` and the finding rows in `src/ass/findings.ts`; the shared codes and the fallback stay in the trunk's `src/errors.ts`.

## Key decisions

_[Only the decisions a reader could not recover from the code. **Each one names what you chose, what you rejected, and why.**]_

**A Review Section is a Platform tab, assessed through the template's per-file grid.** Each Changed File in the tab gets a Y, N, or N/A for each Checklist Item and a comment, and the section gets one result. Rejected: one result per section with optional references only, which is all the use case's Associated Information listed, because it leaves the client's checklist grid unfilled. Rejected: a section per Diff, which contradicts `BR-reviewer-assessment-based-on-checklist` (assessed against the checklist for its Platform). Provisional under `OI-45`.

**The Checklist Items are read from the configured Review Checklist template at request time, per tab.** A Platform's tab is found as cls.md finds it: the one tab whose name ends in ` - <Platform>`, ignoring case; none or several is `503 REVIEW_TEMPLATE_UNAVAILABLE`. No tab name is written in code (`CO-public-repository`). On that tab, the header row is the row whose column A reads `Filename` (as cls.md finds it); the group heading cell reading `Compliance Check` in that row spans the Checklist Item columns, and the item names are the cells directly below it. Labels match after trimming spaces, ignoring case. A label found zero times or more than once, a `Compliance Check` heading that is not a merged range (so its span is unknown), an empty item name, or two items with the same name after trimming and ignoring case, is `503 REVIEW_TEMPLATE_UNAVAILABLE`, because answers are keyed by item name. Rejected: a hard-coded list, which would invent the client's criteria (`OI-44`); and a copy stored on the package at assembly, which is a second source of truth. Reading per tab lets Platform-specific criteria work if the real template has them.

**The sections are the tabs of the package's Review Checklist, not the template's.** Assembly creates a tab only for each Platform the change touches (rev.md). Rejected: the template's three tabs, which would add sections that can never be resolved and so would block closure (`UC-CLS-close-review` 2a). The grid's files are the tab's paths, with each file's Revision, link, and last author taken from the package's Diffs (equal by construction, `BR-diff-checklist-match`).

**Completeness is computed against the template's current Checklist Items.** Answers to items no longer in the template are kept but ignored. A saved `pass`, `fail`, or `needs follow-up` whose grid is no longer complete reads as `in progress`, with the stored result kept, until the Reviewer completes the new items. Rejected: trusting the stored result, which would count a section as resolved with items unanswered (`BR-reviewer-assessment-based-on-checklist`, 5a).

**Progress and "needs follow-up" are derived, not stored.** Rejected: new package statuses such as "Under assessment" or "Needs follow-up", which the glossary and the use cases do not define, and which would compete with the lifecycle that `UC-NOT-notify-reviewers` and `UC-CLS-close-review` own.

**A final result needs a complete grid; no result, or `deferred` with a reason, does not (5a).** A final result over a grid with gaps is not an error: the grid is saved as entered with no result, and the response lists the gaps (5a1, "saves what was entered and keeps the section unresolved"). The page shows them with this message: "Saved, but some checklist answers are missing, so the result was not applied. Complete them, or mark the section deferred with a reason." `deferred` is a fourth result and counts as unresolved, so `BR-reviewer-assessment-based-on-checklist` still holds. Rejected: a `422` that saves nothing, which contradicts 5a1; and refusing every partial save, because a 30-file section (`SCA-review-throughput`) cannot be filled in one sitting.

**`pass` is allowed even when an answer is N.** Provisional until the client answers the open issue on it. Rejected: refusing `pass` while any answer is N, because no rule states it and the Reviewer may judge an N acceptable with a comment. Accepted risk: an auditor may question a `pass` over an N, which is why the question is with the client.

**Each Reviewer has their own assessment per section.** The key is review, Platform, and Reviewer identity. Rejected: one shared assessment per section, which loses who answered what and lets one Reviewer overwrite another. Every participant can read every Reviewer's assessment; only its Reviewer can change it. When several Reviewers assess a section, which assessments make it resolved is open (`OI-67`), so the section list reports each Reviewer's state rather than inventing a combined one.

**The 3a1 alert is computed from the stored package and never blocks saving.** Rejected: re-reading SVN or Jenkins to detect staleness, which adds outage paths to a read and needs a staleness rule nobody has stated (cls.md rejected a re-read at export for the same reason). Telling the Author (3a2) happens outside the system.

**A possible duplicate needs the Reviewer's choice before a second finding is saved (3a).** A match is an `open` finding in the same section with the same `file_path` and the same `checklist_item` (both may be absent). Rejected: merging automatically, which would replace the Reviewer's wording; and fuzzy text matching, which no rule asks for.

**An Author Response is a position, concur or dispute, plus text.** `resolution_status` becomes `concurred` or `disputed`, so 5a's disposition is visible. Rejected: free text only, which leaves the disposition unreadable. Deciding a dispute (the Moderator) is not designed (`OI-15`).

**Assessments and findings carry a version, and a stale one is refused (section 8.2.8).** Rejected: last write wins, which silently drops a second tab's or a second person's edit.

**Each change and its Audit Event are inserted together under the repository lock (section 8.2.9).** Actions: `section assessment saved`, `finding recorded`, `finding edited`, `author response recorded`. `result` names what changed, because `AuditEvent` has no field for it: `<platform>: <state>` for an assessment (for example `alpha: pass`, `alpha: in progress`) and `<finding id>: <status>` for a finding (for example `F-2: open`). Each `event_id` is `evt-` plus a new UUID, so a review can have many events. No comment text, answer, or file content goes into the event.

**A seeded "Notified" package stands in for `UC-NOT-notify-reviewers` until it is built.** Assessment needs only the status value, not anything notification does. Rejected: a "Start review" action that sets "Notified" without notifying anyone, which contradicts that use case's POST-1 and its 4a1 "not yet notified" flag. Rejected: allowing assessment from "Materials assembled", which contradicts PRE-2 of `UC-ASS-assess-review-section`. Cost: a package created in the app cannot reach assessment until `UC-NOT-notify-reviewers` is built, which also needs `UC-REV-validate-package`.

**Severity is not built.** The use case says severity "must be defined by policy", and no policy exists.

**Implementation rules** (to keep from guessing):

- Saving replaces the Reviewer's whole assessment for that section; a file absent from `files` has no answers.
- `line` is a string as the Reviewer typed it (for example `42` or `40-48`), trimmed; it is not checked against the Diff.
- A finding's `checklist_item` and `file_path` are checked against the section's tab, exactly as the grid's are.
- Finding ids are `F-1`, `F-2`, … in creation order within a review, never reused. The repository's `create_comment` chooses the number in the same lock hold as the insert, so two findings recorded at once never share an id, and a new finding is never answered with `FINDING_STALE`; `save_comment` is for edits and Author Responses only. `create_comment` also re-checks PRE-1 and runs the 3a duplicate check in that same lock hold, returning saved (with the numbered finding), not open, or duplicate (with the matching ids), so two identical findings sent at once cannot both be saved.
- An edit checks a `checklist_item` against the template only when it differs from the stored one, so an edit of the wording needs no template even when the page sends every field. The page sends only the fields that changed. A merge from the 3a prompt keeps both lines (`40-48, 120`), not just the existing finding's.
- The Reviewer may edit their own assessment and findings while the package is "Notified"; re-opened reviews are not designed.
- "Notified" is matched exactly, the spelling `UC-NOT-notify-reviewers` uses; every other status is not open.
- Until sign-in lands, any identity counts as assigned; tests use a test-only identity override for the second Reviewer and the Author. In local mode the page shows both the Reviewer's and the Author's forms.
- An unknown Platform in the path gives `404 REVIEW_SECTION_NOT_FOUND`, not the framework's `422`. On a save, an unknown package and an unknown Platform are checked before PRE-2, and PRE-2 before the section's tab and the template.
- The seeded "Notified" package is `rev-0002`, made at startup by a real assembly of the SYN-1 Synthetic Data, with the synthetic Author as its Author.
- Text fields are trimmed; a required one that is blank is invalid. No maximum length is set.
- A finding's `checklist_item` stays optional: the system cannot tell what a finding is based on.
- A disputed or concurred finding is not a possible duplicate, and PATCH runs no duplicate check.
- A tab with no files has `total` 0, so `pass` saves, with the `no_files` alert. Assembly never builds such a tab.
- No Checklist Submission notification is sent: no `ASS` step asks for one, and notification belongs to `NOT`.
- Logs follow section 8.2.7: review id, Platform, finding id, outcome, and code; never comments, descriptions, responses, or answers.

## Data model

_[The **change** this area makes to the data. If nothing changes, say "No change" and give the reason.]_

Adds Section Assessments and Review Comments (findings) to the in-memory repository beside the Review Packages, with an Audit Event for each change. The Review Package itself is unchanged. Storage remains the v1.0.0 in-memory repository; moving it to PostgreSQL is a separate, later change for every area.

```mermaid
erDiagram
    REVIEW_PACKAGE ||--o{ SECTION_ASSESSMENT : "assessed in"
    SECTION_ASSESSMENT ||--o{ FILE_ASSESSMENT : "answers per file"
    FILE_ASSESSMENT ||--o{ COMPLIANCE_ANSWER : "per Checklist Item"
    REVIEW_PACKAGE ||--o{ REVIEW_COMMENT : "findings"
    REVIEW_PACKAGE ||--o{ AUDIT_EVENT : records

    SECTION_ASSESSMENT {
        string review_id PK, FK
        string platform PK
        string reviewer_identity PK
        string result "pass, fail, needs follow-up, deferred, or null"
        string reason "required for deferred"
        int version
        datetime updated_at_utc
    }
    FILE_ASSESSMENT {
        string path PK
        string comment
    }
    COMPLIANCE_ANSWER {
        string checklist_item PK
        string answer "Y, N, N/A"
    }
    REVIEW_COMMENT {
        string review_id PK, FK
        string finding_id PK
        string platform
        string reviewer_identity
        string description
        string checklist_item "optional"
        string file_path "optional"
        string line "optional, needs file_path"
        string resolution_status "open, concurred, disputed"
        string author_position "concur, dispute, or null"
        string author_response_text
        int version
        datetime created_at_utc
        datetime updated_at_utc
    }
```

A finding's lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Open: Reviewer records (step 4)
    Open --> Open: Reviewer edits or merges (3a2), only while Open
    Open --> Concurred: Author concurs (5a)
    Open --> Disputed: Author disputes (5a)
    Concurred --> Disputed: Author changes response
    Disputed --> Concurred: Author changes response
```

How export maps these fields to the checklist's columns is not decided here; see Open questions & risks.

## Reuse & cross-cutting

_[Which existing services, components, and conventions this area uses rather than rebuilding.]_

- Error handling: section 8.2.1, one translation in `backend/app/errors.py`.
- API conventions: section 8.2.3, the envelope; routes sit under `/api/v1/review-packages/{reviewId}` beside `assembly` and `export`.
- Code conventions: section 8.2.4; the area lives in `app/ass/` and `src/ass/`.
- Validation: section 8.2.5; the server's checks are authoritative, and the page's gap highlighting is a convenience.
- Configuration: section 8.2.6; no new setting. The Checklist Items come from cls.md's `REVVIEW_CHECKLIST_TEMPLATE`.
- Logging: section 8.2.7, as in the implementation rules.
- Persistence and concurrency: section 8.2.8, the version check and the repository lock.
- Auditing: section 8.2.9, the existing `AuditEvent` and replaceable clock.
- Time: section 8.2.2; UTC stored, Central Time shown.
- Testing: section 8.2.10; Synthetic Data, the synthetic templates from PR #70's sandbox script, FastAPI's `TestClient`.
- Frontend: the trunk's `request` and `messageFor`, as rev.md and cls.md use them.

## Tests

_[One row per flow: the main success scenario and **every** extension this document realizes. No code.]_

| Use case, flow | Level | Asserts |
|---|---|---|
| UC-ASS-assess-review-section main, steps 1–6 | integration | A "Notified" Synthetic Data package lists one section per checklist tab with `unassessed`; the section view returns the template tab's Checklist Items, that tab's Changed Files and Diffs, and the preselected build; a complete grid with `pass` returns `200` with `version` 1; one Audit Event is inserted with the server's clock time; the list then shows the section as `pass` with `answered` equal to `total`; a second section can then be assessed |
| Step 2, criteria lookup | unit | The Platform's tab is found by its ` - <Platform>` suffix, ignoring case; items are read under the merged `Compliance Check` heading on the header row; a moved header row still works; no matching tab or several, a missing or repeated label, an unmerged heading, an empty item name, or two items with the same name raises the template error |
| Sections and template drift | integration | The section list has only the package's checklist tabs. After the template gains an item, a section saved as `pass` reads as `in progress` with the new item in `gaps`; an answer to a removed item is ignored |
| PRE-3, template unavailable | integration | With no template configured, the section view gives `503 REVIEW_TEMPLATE_UNAVAILABLE` |
| 3a, incomplete or stale evidence | integration | Each cause gives its alert: a `missing` entry for a file in the tab, SVN or Jenkins evidence not `available`, no preselected build, a tab with no files. A save still succeeds |
| 4a, defect revealed | integration | Saving `fail` or `needs follow-up` makes `needs_follow_up` true; `pass` alone leaves it false |
| 5a, incomplete assessment | integration | `pass`, `fail`, or `needs follow-up` over a grid with gaps gives `200` with `result_applied` `false`, `gaps` naming them, the grid saved as entered, `result` `null`, state `in progress`, and one Audit Event with result `<platform>: in progress`; `null` saves as `in progress`; `deferred` without a reason gives `422 ASSESSMENT_INVALID`, and with one saves as `deferred`. `in progress` and `deferred` count as unresolved |
| `pass` over an N | integration | A complete grid with an N and result `pass` saves (provisional decision) |
| PRE-2 | integration | Saving an assessment or recording a finding on a package not "Notified" gives `409 REVIEW_NOT_OPEN_FOR_ASSESSMENT`; reads still succeed |
| Invalid grid | integration | A path not in the tab, an unknown item, an answer outside Y/N/N/A, or a duplicate path gives `422 ASSESSMENT_INVALID` |
| Stale assessment (8.2.8) | integration | A save with an old `version` gives `409 ASSESSMENT_STALE` and leaves the stored assessment and Audit Events unchanged |
| Two Reviewers | integration | Two Reviewer identities save different results for the same section; each reads back their own as `assessment`, and both appear read-only in `assessments` and in the section list. The Author's view lists both. `needs_follow_up` is true when either one's result is `fail` |
| Unknown package or section | integration | `404 REVIEW_PACKAGE_NOT_FOUND`; a Platform without a tab gives `404 REVIEW_SECTION_NOT_FOUND` |
| UC-ASS-record-findings main, steps 1–5 | integration | POST gives `201` with `F-1`, `open`, `version` 1, the section's Platform, and one Audit Event; the findings list returns it; `needs_follow_up` is true |
| Record-findings 2a | integration | A finding with no file and no line saves; a `line` without `file_path` gives `422 FINDING_INVALID` |
| Record-findings 3a | integration | A second finding with the same section, file, and item gives `409 FINDING_POSSIBLE_DUPLICATE` naming `F-1` and saves nothing; PATCH on `F-1` edits it; POST with `confirm_new` saves `F-2`. A match against a `concurred` finding is not a duplicate |
| Record-findings 5a | integration | `concur` gives `concurred`, `dispute` gives `disputed`; the finding stays listed with its position and text; a disputed finding keeps `needs_follow_up` true and a concurred one does not; a missing position gives `422`; a stale `version` gives `409 FINDING_STALE` |
| Findings outside "Notified" or after a response | integration | PATCH and the author-response PUT on a package not "Notified" give `409 REVIEW_NOT_OPEN_FOR_ASSESSMENT`; PATCH on a `concurred` or `disputed` finding gives `409 FINDING_NOT_OPEN`; the Author may still change concur to dispute while "Notified" |
| Invalid finding | integration | A blank description, a file not in the tab, or an item not in the tab gives `422 FINDING_INVALID`; an unknown finding id gives `404 FINDING_NOT_FOUND` |
| Audit content (8.2.9) | integration | Every save inserts exactly one event with actor, action, review id, a `result` naming the Platform or finding id, a unique `event_id`, and UTC time, and no comment, description, or answer text |
| `SEC-role-based-review-access` | integration, when `SEC-authenticated-access` lands | A non-participant gets `403` on every route; the Author gets `403` on the assessment PUT and finding POST/PATCH; a Reviewer gets `403` on the author-response PUT and on another Reviewer's finding |
| Page: helpers and messages | unit (Vitest) | The gap helper lists unanswered file × item pairs; the progress label reads `answered/total` and the state; `messageFor` gives each Error messages row, with the server's message where shown |
| Seeded "Notified" package | integration | At startup the repository holds the seeded package with status "Notified"; the section list returns one unassessed section per checklist tab, and an assessment save succeeds |
| Page: assess and record | manual, end to end | With the seeded "Notified" Synthetic Data package: assess a section to `pass`, save another partly and as `deferred`, record a finding, hit the duplicate prompt, and concur or dispute as the Author. Recorded in the pull request under How it was verified |

## Changes to the architecture-of-record

_[List each change to the architecture-of-record in one line, or "None".]_

Section 5.2: the `ASS` row's Depends on adds Export, because Review Assessment reads the Review Checklist template's Checklist Items through Export's `TemplateStore`.

## Open questions & risks

_[What this design could not settle and who can, and what could go wrong that you are accepting.]_

- **Build order.** PR #70 (merged, for `TemplateStore`) → PR #71 → `SEC-authenticated-access` → this area. Until `UC-NOT-notify-reviewers` is built, only the seeded package and test packages are "Notified"; a package created in the app cannot be assessed.
- **Assessment shares export's template setting.** If `REVVIEW_CHECKLIST_TEMPLATE` is not configured, assessment fails with `503 REVIEW_TEMPLATE_UNAVAILABLE` as export does. Review Preparation's own template check exists only in rev.md; the code has none.
- **How export fills the Reviewer columns is undecided.** Reviewer Comments could come from both the per-file comment and the findings; the Author Response column holds one value per file row, but responses are recorded per finding; a file can have several findings, each with its own line; and one Reviewer column cannot hold several Reviewers' assessments. A later `CLS` change to cls.md decides the mapping; v1.0.0 export leaves those columns blank.
- **Provisional client answers this design builds on:** `OI-45` (a section is a Platform tab) and `OI-44` (the Checklist Items are the template's, read per tab).
- **Client questions raised by this design** (in [OPEN-ISSUES.md](../requirements/OPEN-ISSUES.md)): the sign-off rule when several Reviewers assess one section; what makes evidence "stale" for 3a; the finding disposition values and who closes a finding (with `OI-15`); and whether `pass` may stand over an N answer.
- **Out of scope:** 3a2 (the Reviewer tells the Author or asks for a correction, outside the system); notifying the Author of a finding (no step asks for it); export of Reviewer entries; the Moderator Decision and Escalation Outcome (`OI-15`); severity (no policy); re-opened reviews and Review Rounds; real sign-in and reviewer assignment (`FR-SYNC-reviewer-bidirectional`); AI suggestions.

---

## Working this document with your agent

_[Delegate: drafting the diagrams; listing the existing files a class should extend; filling the contract rows; proposing the test row for each extension; checking that every identifier this document cites exists._

_Keep human: which side of the "would a wrong guess break something" line each detail falls on; every key decision; and the approval, which is a teammate's review of the pull request._

_**The specific failure to watch for: scope that nobody asked for.** Read the sequence labels: every interaction should name the use case step it implements.]_

---

## The questions test (before you open the pull request)

_[Start a **fresh** agent session in plan mode. Give it only the use case, the business rules it cites, the architecture-of-record's section 8, and this document, and ask:_

> _List every point you would still have to guess to implement `UC-ASS-assess-review-section` and `UC-ASS-record-findings`. For each, say what you would guess and whether a wrong guess could violate a requirement. Do not write code._

_For each item, either fix this document or keep the guess with one line saying why a wrong guess breaks no requirement. Paste the list into the pull request description under How it was verified, inside a collapsed `<details><summary>Questions test</summary> … </details>` block.]_
