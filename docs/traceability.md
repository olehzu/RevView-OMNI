# Traceability Matrix

**Project:** RevView/OMNI
**Team:** Team 8
**Version:** 0.2
**Last checked:** 2026-11-20, Ralph Castilleja (teammate review pending)

---

_**How to use this file.** Maintain links from business objectives and features to requirements, design, code, and tests. Cite identifiers instead of copying requirement text. An empty cell is an unresolved link, not evidence of completion._

## 1. Feature to use case area

Features and MVP inclusion come from [vision and scope section 4.3](requirements/vision-and-scope.md#43-mvp-scope); descriptions are in section 4.2 and business objectives in section 2.2. Areas are defined in [the use-case list](requirements/use-cases.md#3-use-case-list).

The objective and area mappings below are proposed trace links based on those descriptions and the existing use cases. `REV` prepares the materials that `ASS` consumes; `NOT` coordinates notification; `CLS` retains evidence at closure. Team review must confirm these mappings.

| Feature | Business objectives | Use case areas |
|---|---|---|
| `FEAT-review-initiation` | `BO-review-setup-time`, `BO-review-completion-rate` | `REV` |
| `FEAT-context-assembly` | `BO-review-setup-time`, `BO-review-consistency` | `REV`, `ASS` |
| `FEAT-diff-and-source-prep` | `BO-review-setup-time`, `BO-review-consistency`, `BO-audit-readiness` | `REV`, `ASS` |
| `FEAT-checklist-mapping` | `BO-review-completion-rate`, `BO-review-consistency` | `REV`, `ASS` |
| `FEAT-integrity-validation` | `BO-review-completion-rate`, `BO-review-consistency` | `REV` |
| `FEAT-review-notification` | `BO-review-awareness` | `NOT` |
| `FEAT-evidence-retention` | `BO-audit-readiness` | `CLS` |
| `FEAT-admin-and-configuration` |  |  |

`FEAT-admin-and-configuration` is explicitly outside the MVP. Its empty cells record that no business-objective or use-case-area assignment is currently specified; no administration use case is invented here. This is a known coverage gap for team disposition, rather than a completed feature mapping.

**Checks (2026-11-20):**

1. All eight named features in section 4.3 are present. All seven MVP features have an area; the deferred administration feature has none, as noted above.
2. All four defined areas (`REV`, `NOT`, `ASS`, `CLS`) are reached by an MVP feature. Every objective identifier used above is defined in vision and scope section 2.2.

---

## 2. Business rule to what enforces it

This table includes every rule defined in [business-rules.md section 2](requirements/business-rules.md#2-rules). Sources are copied from that document, expanding “same document” to its title. “Enforced by” lists only use cases whose **Business Rules** field explicitly cites the rule; a citation is a specification link, not proof that enforcement is implemented.

| Business rule | Source | Enforced by |
|---|---|---|
| `BR-svn-diff-required` | RevView/OMNI Review Helper Application Concept document, Section 8. | [`UC-REV-assemble-materials`](requirements/use-cases.md#uc-rev-assemble-materials-assemble-review-materials) |
| `BR-review-package-exportable` | RevView/OMNI Review Helper Application Concept document, Sections 7–8. | [`UC-CLS-close-review`](requirements/use-cases.md#uc-cls-close-review-close-a-review-and-retain-evidence), [`UC-CLS-export-review-artifacts`](requirements/use-cases.md#uc-cls-export-review-artifacts-export-review-artifacts-to-svn) |
| `BR-diff-checklist-match` | RevView/OMNI Review Helper Application Concept document, Section 7.3. | [`UC-REV-assemble-materials`](requirements/use-cases.md#uc-rev-assemble-materials-assemble-review-materials), [`UC-REV-validate-package`](requirements/use-cases.md#uc-rev-validate-package-validate-review-package-completeness) |
| `BR-review-nine-parts` | Sumalee Rodolph, [2026-11-06 meeting and written follow-up](requirements/client-meeting/client-interview-2026-11-06.md#5-what-is-hard-about-it), `OI-31` and `OI-36`. | [`UC-REV-create-review`](requirements/use-cases.md#uc-rev-create-review-create-a-review-package), [`UC-REV-validate-package`](requirements/use-cases.md#uc-rev-validate-package-validate-review-package-completeness) |
| `BR-review-package-required` | RevView/OMNI Review Helper Application Concept document, Section 7; package organization revised by Sumalee Rodolph, [2026-11-06 meeting and written follow-up](requirements/client-meeting/client-interview-2026-11-06.md#5-what-is-hard-about-it), `OI-31` and `OI-36`. | [`UC-REV-create-review`](requirements/use-cases.md#uc-rev-create-review-create-a-review-package), [`UC-REV-assemble-materials`](requirements/use-cases.md#uc-rev-assemble-materials-assemble-review-materials), [`UC-REV-validate-package`](requirements/use-cases.md#uc-rev-validate-package-validate-review-package-completeness), [`UC-NOT-notify-reviewers`](requirements/use-cases.md#uc-not-notify-reviewers-notify-reviewers), [`UC-CLS-close-review`](requirements/use-cases.md#uc-cls-close-review-close-a-review-and-retain-evidence) |
| `BR-reviewer-assessment-based-on-checklist` | RevView/OMNI Review Helper Application Concept document, Sections 2.1 and 2.3. | [`UC-ASS-assess-review-section`](requirements/use-cases.md#uc-ass-assess-review-section-assess-a-review-section), [`UC-ASS-record-findings`](requirements/use-cases.md#uc-ass-record-findings-record-review-findings) |
| `BR-review-record-fields` | RevView/OMNI Review Helper Application Concept document, Section 7.1. **Flagged:Needs_Review** the source document marks this information as possibly automatable, so which fields stay human-entered vs. system-derived may change — confirm with the client before treating the field list as fixed. |  |
| `BR-ai-human-override` | RevView/OMNI Review Helper Application Concept document, Sections 5, 5.3. | [`UC-ASS-assess-review-section`](requirements/use-cases.md#uc-ass-assess-review-section-assess-a-review-section), [`UC-ASS-record-findings`](requirements/use-cases.md#uc-ass-record-findings-record-review-findings) |
| `BR-author-owns-change-rationale` | RevView/OMNI Review Helper Application Concept document, Section 5. |  |
| `BR-no-student-prod-access` | RevView/OMNI Review Helper Application Concept document, Section 12. **Flagged:Needs_Review** confirm this is still current IT policy directly with the client/IT, since it drives the sandbox architecture for the whole project. |  |
| `BR-sprint-handoff-cadence` | RevView/OMNI Review Helper Application Concept document, Section 13. |  |
| `BR-build-tagging` | RevView/OMNI Review Helper Application Concept document, Section 13.1. |  |
| `BR-discrepancy-next-sprint` | RevView/OMNI Review Helper Application Concept document, Section 13.1. |  |

The following six rules have no citation in any use case's Business Rules field, so their enforcement cells are intentionally empty:

- `BR-review-record-fields`.
- `BR-author-owns-change-rationale`.
- `BR-no-student-prod-access`.
- `BR-sprint-handoff-cadence`.
- `BR-build-tagging`.
- `BR-discrepancy-next-sprint`.

An empty cell does not mean the team has decided to ignore a rule. In particular, `FR-EXPORT-legacy-format` also cites `BR-review-package-exportable`, and the SRS cites `BR-no-student-prod-access` through the sandbox-development constraint and `BR-review-nine-parts` in its domain model. These are additional specification links, not use-case Business Rules citations. Delivery-process rules may need process evidence rather than application use cases; the team must decide ownership and record any policy decision in [OPEN-ISSUES.md](requirements/OPEN-ISSUES.md).

**Checks (2026-11-20):**

1. All 13 defined rules appear exactly once; seven have explicit use-case citations and six have empty enforcement cells.
2. Every rule identifier cited in the eight use cases' Business Rules fields exists in business-rules.md. All concrete `BR-*` citations in the SRS also resolve. Template examples and identifier-pattern instructions are excluded from this check.
3. `BR-review-record-fields` and `BR-no-student-prod-access` retain their source document's **Flagged:Needs_Review** qualifications; this matrix does not resolve them.

---

## 3. Release plan and implementation traceability

One row tracks each of the eight use cases and each of the three functional requirements defined in [SRS section 5.2](requirements/software-requirements-specification.md#52-non-use-case-functional-requirements). Template examples such as `FR-SAVE-autosave-active` are not project requirements.

**Release:** the allowed assignments are `v0.1.0`, `v0.2.0`, `v1.0.0`, `Spring`, or `Out`. Assembly is assigned `v0.1.0` as the proving slice ([architecture section 6](design/architectural-design.md#6-runtime-view) and the Block 7 instruction). The other nine were set by the team on 2026-11-09 (Oleh Zubariev, deciding for the team), following the client's roadmap in the concept document: the author side first (`v0.2.0`), then export, notification, and auditing to complete this semester's MVP (`v1.0.0`), and the reviewer side next semester (`Spring`).

**Release adjustment (2026-11-20, Ralph’s checklist item 2):** `UC-REV-validate-package` leaves `v0.2.0`. `UC-REV-create-review` also leaves it: no implementation PR from Francisco was merged by the Thursday-noon cutoff (the repository still has only the unbuilt [issue #47](https://github.com/olehzu/RevView-OMNI/issues/47)). Both move to `v1.0.0`, the next planned release, keeping author preparation ahead of reviewer notification and export. Ralph delegated the destination choice on 2026-11-20; this planning assignment does not establish build completion or verification.

**Release adjustment (2026-12-09, recorded by Oleh Zubariev):** the Release column now matches what `v1.0.0` shipped. `UC-ASS-assess-review-section`, `UC-ASS-record-findings`, and `UC-CLS-close-review` were needed for the MVP and are in `v1.0.0`. `UC-REV-validate-package` and `UC-NOT-notify-reviewers` were not built and move to `Spring`; the client still has to confirm that move. Sumalee Rodolph tested the deployed `v1.0.0` (`4e162de`) by 2026-12-09, and the team's manual checks below were done on the same deployment.

**Build / Verify:** use the status words expected by `/design` and `/implement`. Build starts at `❌ Not started`; `/design` sets it to `📐 Designed`, and `/implement` advances it to `🟡 In progress` or `✅ Built`. Verify starts at `🔎 None`; use `🟡 Partial` for incomplete coverage and `✅ Verified` only when tests cover the main flow and every extension and pass. A release assignment or documentation PR does not establish implementation or verification.

**Design / Code / Tests:** leave Design empty until `/design` fills it with `design/<area>.md`. `/implement` fills Code and Tests with the implementation and test links. Local, uncommitted proposals and paths suggested in build-context issues are not evidence of merged work.

| Use case / functional requirement | Release | Build | Design | Code | Tests | Verify |
|---|---|---|---|---|---|---|
| [`UC-REV-create-review`](requirements/use-cases.md#uc-rev-create-review-create-a-review-package) | `v1.0.0` | ✅ Built (main, 1a, 3a; 1b reports Jira as unavailable, but **Enter Manually** waits for `OI-59`; #65) | [design/rev.md](design/rev.md) | [backend/app/rev/creation.py](../backend/app/rev/creation.py), the creation and ticket routes in [backend/app/rev/router.py](../backend/app/rev/router.py), the ticket adapter in [backend/app/integration/](../backend/app/integration/); page: [frontend/src/rev/TicketDashboard.tsx](../frontend/src/rev/TicketDashboard.tsx), [ReviewCreationPage.tsx](../frontend/src/rev/ReviewCreationPage.tsx), [tickets.ts](../frontend/src/rev/tickets.ts) | [test_review_creation.py](../backend/tests/test_review_creation.py) (main then assembly, 1a missing description, 3a invalid Platforms, unknown ticket, duplicate review id, UTC creation time); [test_jira_tickets.py](../backend/tests/test_jira_tickets.py) (dashboard, ticket detail, unknown ticket, 1b Jira unavailable); [tickets.test.ts](../frontend/src/rev/tickets.test.ts) (API calls, filtering, messages). Main flow checked manually on the deployed `v1.0.0` (2026-12-09). Gap: 1b's manual entry not built (`OI-59`) | 🟡 Partial |
| [`UC-REV-assemble-materials`](requirements/use-cases.md#uc-rev-assemble-materials-assemble-review-materials) | `v0.1.0` | 🟡 In progress (main, 2a1, 4a1; the review package page, #51; SVN read through the command-line adapter with each file's last author, #67; Jenkins still a fake) | [design/rev.md](design/rev.md) | [backend/app/rev/](../backend/app/rev/), [backend/app/integration/](../backend/app/integration/), [backend/app/errors.py](../backend/app/errors.py); page: [frontend/src/rev/](../frontend/src/rev/), trunk [frontend/src/api.ts](../frontend/src/api.ts), [frontend/src/errors.ts](../frontend/src/errors.ts), [frontend/src/AppLayout.tsx](../frontend/src/AppLayout.tsx) | [backend/tests/test_rev_review_packages.py](../backend/tests/test_rev_review_packages.py) (main, 2a1, 4a1, SVN and Jenkins unavailable, PRE-1, unknown package), [backend/tests/test_rev_assembly.py](../backend/tests/test_rev_assembly.py) (step 3 classify; no branch, several branches, no Changed Files, unclassifiable path); page: [frontend/src/api.test.ts](../frontend/src/api.test.ts) (envelope success, error, API unreachable), [frontend/src/errors.test.ts](../frontend/src/errors.test.ts) (shared codes, fallback), [frontend/src/rev/reviewPackage.test.ts](../frontend/src/rev/reviewPackage.test.ts) (every area error code, step 3 grouping, evidence, choosing the package, 4a1 "no matching Jenkins Build", reload after error); main, PRE-1, unknown package manually checked in [PR #54](https://github.com/olehzu/RevView-OMNI/pull/54). Untested: 2a2, 4a2, 5a (not built); real sandbox adapters; page rendering (no component-test library, so 2a1, 4a1, and outages on screen only through the plain functions) | 🟡 Partial — 2a2, 4a2, 5a not built or tested; real sandbox adapters and page rendering untested |
| [`UC-REV-validate-package`](requirements/use-cases.md#uc-rev-validate-package-validate-review-package-completeness) | `Spring` | ❌ Not started | | | | 🔎 None |
| [`UC-NOT-notify-reviewers`](requirements/use-cases.md#uc-not-notify-reviewers-notify-reviewers) | `Spring` | ❌ Not started | | | | 🔎 None |
| [`UC-ASS-assess-review-section`](requirements/use-cases.md#uc-ass-assess-review-section-assess-a-review-section) | `v1.0.0` | ✅ Built (main, PRE-2, PRE-3, 3a1, 4a's needs follow-up, 5a; roles wait for `SEC-authenticated-access`; 4a1's finding is `UC-ASS-record-findings`; seeded "Notified" package `rev-0002` until `UC-NOT-notify-reviewers`) | [design/ass.md](design/ass.md) | [backend/app/ass/](../backend/app/ass/), the assessment store in [backend/app/rev/repository.py](../backend/app/rev/repository.py), "Notified" in [backend/app/rev/models.py](../backend/app/rev/models.py), the seed in [backend/app/rev/fixtures.py](../backend/app/rev/fixtures.py); page: [frontend/src/ass/](../frontend/src/ass/), the section list in [frontend/src/rev/ReviewPackagePage.tsx](../frontend/src/rev/ReviewPackagePage.tsx) | [test_ass_assessment.py](../backend/tests/test_ass_assessment.py) (main steps 1–6, PRE-2, PRE-3, 3a every alert, 4a, 5a, pass over an N, invalid grid, stale version, two Reviewers, template drift, unknown package or section, audit content, seeded package); [test_ass_criteria.py](../backend/tests/test_ass_criteria.py) (step 2 Checklist Item lookup, assessment store); [assessment.test.ts](../frontend/src/ass/assessment.test.ts) (gap helper, progress label, Central Review Date, every error message, API calls). Gaps: `SEC-role-based-review-access` untested (no sign-in yet); page rendering has no automated test (the browser walk-through with `rev-0002` was checked manually on the deployed `v1.0.0` (2026-12-09)) | 🟡 Partial |
| [`UC-ASS-record-findings`](requirements/use-cases.md#uc-ass-record-findings-record-review-findings) | `v1.0.0` | ✅ Built (main, 2a, 3a, 5a; roles wait for `SEC-authenticated-access`; severity not built, no policy; disputes are not decided, `OI-15`) | [design/ass.md](design/ass.md) | [backend/app/ass/findings.py](../backend/app/ass/findings.py), the finding routes in [backend/app/ass/router.py](../backend/app/ass/router.py), `ReviewComment` in [backend/app/ass/models.py](../backend/app/ass/models.py), the finding store in [backend/app/rev/repository.py](../backend/app/rev/repository.py), `needs_follow_up` in [backend/app/ass/assessment.py](../backend/app/ass/assessment.py); page: [frontend/src/ass/FindingsPanel.tsx](../frontend/src/ass/FindingsPanel.tsx), [frontend/src/ass/findings.ts](../frontend/src/ass/findings.ts) | [test_ass_findings.py](../backend/tests/test_ass_findings.py) (main steps 1–5, 2a, 3a merge and keep separate, 5a concur and dispute, PRE-1 on every write, answered finding not editable, invalid finding, unknown ids, template needed only for an item, stale version, audit content and logs, the store's numbering under concurrency, `needs_follow_up` from findings); [findings.test.ts](../frontend/src/ass/findings.test.ts) (2a prompt, 3a match and merge helpers, every error message, API calls). Gaps: `SEC-role-based-review-access` untested (no sign-in yet); page rendering has no automated test; the browser walk-through was checked manually on the deployed `v1.0.0` (2026-12-09) | 🟡 Partial |
| [`UC-CLS-close-review`](requirements/use-cases.md#uc-cls-close-review-close-a-review-and-retain-evidence) | `v1.0.0` | ✅ Built (main, 2a, 3a, 4a, POST-1, POST-2; the closure part of `FR-AUDIT-action-log`; the closer is the synthetic Author on the shared demo account; Reviewer and Moderator roles wait for role enforcement; the Jira transition is `OI-74`) | [design/cls.md](design/cls.md) | [backend/app/cls/closure.py](../backend/app/cls/closure.py), [closure_models.py](../backend/app/cls/closure_models.py), the closure routes in [router.py](../backend/app/cls/router.py), the closure fields in [checklist.py](../backend/app/cls/checklist.py) and [record.py](../backend/app/cls/record.py), `generate` and `commit` in [export.py](../backend/app/cls/export.py), the closure store in [backend/app/rev/repository.py](../backend/app/rev/repository.py), `list_files` and removal in [backend/app/integration/](../backend/app/integration/); page: [frontend/src/cls/ClosurePanel.tsx](../frontend/src/cls/ClosurePanel.tsx), [closeReview.ts](../frontend/src/cls/closeReview.ts) | [test_cls_closure.py](../backend/tests/test_cls_closure.py) (main steps 1–5, the committed documents, checklist and record content, 2a every state, 3a refusals and formal disposition, 4a every failure then retry, refused before the freeze, stale `seen`, template drift, concurrency, outcome fixed, freeze, stale Diffs and a folder that changes, not closable, plain export after closure, log line, the store's transitions); [test_identity.py](../backend/tests/test_identity.py) (closure `401` and foreign-package `403`); [test_svn_cli_sandbox.py](../backend/tests/test_svn_cli_sandbox.py), [test_svn_cli_commit.py](../backend/tests/test_svn_cli_commit.py), [test_integration_fakes.py](../backend/tests/test_integration_fakes.py) (listing and removal); [closeReview.test.ts](../frontend/src/cls/closeReview.test.ts) (Closure panel rules, calls, every message). Gaps: "Close, roles" untested (no Reviewer or Moderator roles yet); closing `rev-0002` and opening both closed files, downloaded from the closure view, in Excel and Word was checked manually on the deployed `v1.0.0` (2026-12-09); page rendering has no automated test | 🟡 Partial |
| [`UC-CLS-export-review-artifacts`](requirements/use-cases.md#uc-cls-export-review-artifacts-export-review-artifacts-to-svn) (proposed elaboration of `FR-EXPORT-legacy-format`; team/client review pending) | `v1.0.0` (inherits the existing export requirement assignment) | ✅ Built (main, including step 5's download of each committed file, amended 2026-12-05; 2a status, 2b, 3a, 3b, 4a; 2a authorization waits for `SEC-authenticated-access`; POST-3 deferred to Spring) | [design/cls.md](design/cls.md) | [backend/app/cls/](../backend/app/cls/), `commit_files` and `read_file` in [backend/app/integration/](../backend/app/integration/), [frontend/src/cls/](../frontend/src/cls/), [sandbox/templates/](../sandbox/templates/) | [test_cls_export.py](../backend/tests/test_cls_export.py) (main, 2a status, 2b, 3a, 3b, 4a, label lookup, repeat export, unknown package; step 5 download: each file as committed, name not this package's, absent at the Revision, bad Revision, SVN unavailable, unknown package, unsafe ticket key, log line); [test_svn_cli_commit.py](../backend/tests/test_svn_cli_commit.py) (4a1, 4a2); [test_svn_cli_read.py](../backend/tests/test_svn_cli_read.py) (step 5, the CLI read); [test_svn_cli_sandbox.py](../backend/tests/test_svn_cli_sandbox.py) (`SI-svn-write`; step 5, the read of committed bytes); [exportArtifacts.test.ts](../frontend/src/cls/exportArtifacts.test.ts) (Export panel; `downloadFile` and `downloadMessage`). Gaps: 2a authorization untested (no sign-in yet); saving a downloaded file has no automated test (no DOM test library). Exporting TKT-1001, downloading each file, and opening them in Excel and Word was checked manually on the deployed `v1.0.0` (2026-12-09) | 🟡 Partial |
| [`FR-EXPORT-legacy-format`](requirements/software-requirements-specification.md#52-non-use-case-functional-requirements) | `v1.0.0` | ✅ Built, through `UC-CLS-export-review-artifacts` and `UC-CLS-close-review` | [design/cls.md](design/cls.md) | As in those two rows | As in those two rows. The Excel and Word files were opened and checked manually on the deployed `v1.0.0` (2026-12-09). Gap: checked only against the synthetic look-alike templates, not the client's own | 🟡 Partial |
| [`FR-AUDIT-action-log`](requirements/software-requirements-specification.md#52-non-use-case-functional-requirements) | `v1.0.0` | ❌ Not started | | | | 🔎 None |
| [`FR-SYNC-reviewer-bidirectional`](requirements/software-requirements-specification.md#52-non-use-case-functional-requirements) | `Spring` | ❌ Not started | | | | 🔎 None |

**PR #12 update (2026-11-13):** The proposed export use case adds an eleventh row, elaborating the existing export requirement without a new release assignment. Its export rule is `BR-review-package-exportable`; approval and implementation are pending.

**Block 8 decision checklist:**

- ~~Assign the remaining nine releases from the allowed values above and record the meeting/date supporting the decisions.~~ Done 2026-11-09.
- Confirm feature/objective/area mappings and disposition of the deferred administration feature.
- Assign owners for the six rule-citation gaps; record agreed requirement or process links without inventing new policy.
- Confirm the proving slice can demonstrate assembly with an existing package fixture before other workflow use cases are built.

**Checks (2026-11-20):** all eight use cases and all three defined `FR-*` requirements appear exactly once. Assembly remains Build `🟡 In progress` and Verify `🟡 Partial`; the other ten rows have no merged design, implementation, or tests and remain `❌ Not started` / `🔎 None`. All existing Markdown link destinations and heading anchors were checked on GitHub `main` after PRs #54 and #55 merged; the previously plain-text Code and Tests paths now link to their existing files and folders. The five cited test files were read against the design test list and use-case extensions; no row qualifies as `✅ Verified`. Targeted rerun: 41 backend tests and 86 frontend tests passed using the existing installed dependencies; the page’s manual check is evidence from PR #54, not a new end-to-end run.

---

## Maintaining the matrix

**Demo authentication (2026-12-05):** `SEC-authenticated-access` has a
[Supabase demo design](design/identity.md), with API protection and
[backend authentication tests](../backend/tests/test_identity.py), plus
[frontend session tests](../frontend/src/auth/session.test.ts). Only the shared
test account may use the synthetic workspace. Real-provider and deployed-browser
verification await project configuration; corporate identity remains `OI-23`.
This does not mark any use case or production authentication fully verified.

When a requirement is implemented, update its Design, Code, and Tests links in the same pull request. Record verification evidence separately from build completion and keep failed or unexecuted checks visible. When source requirements change, rerun the feature coverage, rule citation, and requirement-row checks before updating the last-checked date.
