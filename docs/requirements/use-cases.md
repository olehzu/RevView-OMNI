# Use Cases

**Project:** RevView/OMNI
**Team:** Team 8
**Client:** Sumalee Rodolph - AppliedAvionics
**Version:** 0.2 (draft for team review)

---

_**How to use this template.** Instructions appear in italic square brackets. Fill in underneath them and leave them in place until the document is stable._

_**What a use case is.** One goal a user can accomplish with your system, written as the dialogue between the actor and the system, including what happens when it goes wrong. It is the unit of work in this course: one use case becomes one issue, one branch, one pull request, and one set of tests._

_**Why the use case and not the user story.** You will meet user stories in industry, and they are a good planning tool: "As a student, I want to submit my report so that I get credit." A story is deliberately under-specified, because it is a **placeholder for a conversation** that happens later, between people. That is exactly the wrong property when the thing building your code is an agent that will implement precisely what the specification says and never ask what you meant. Use stories to plan and prioritize. Build against use cases._

_The difference that matters is the parts a story does not have: preconditions, the step-by-step flow, and above all the **extensions**, which is where the failure paths live. Most defects your team ships this semester will be in a path nobody wrote down._

## Identifiers

Use cases are identified as `UC-<AREA>-<slug>`, where the area code groups related functionality and the slug is coined from the goal. The RevView/OMNI use cases below map to the product features documented in [vision-and-scope.md](vision-and-scope.md).

## Revision History

| Date | Version | Description | Author |
|---|---|---|---|
| 2026-09-25 | 0.1 | Initial use cases for RevView/OMNI review-preparation, review, and closure workflow | Cong Le |
| 2026-10-18 | 0.1 | Business Rules fields cite only rules defined in business-rules.md | Oleh Zubariev |
| 2026-11-13 | 0.2 draft | Propose artifact export and clarify scenario flow; preserve automatic assembly and current business-rule citations | Ralph Castilleja (proposed revision) |
| 2026-11-16 | 0.2 draft | Apply the 2026-11-06 package organization (issue #45); preserve remaining client questions | Ralph Castilleja |
| 2026-12-05 | 0.3 draft | `UC-CLS-export-review-artifacts` step 5: the participant can open each committed file, so the export is usable where the SVN location is not reachable from the browser | Oleh Zubariev |
| 2026-12-05 | 0.3 draft | `UC-ASS-assess-review-section`: add the deferred result and the per-file checklist answers, and leave closure to `UC-CLS-close-review`; `UC-ASS-record-findings`: cite the glossary's Review Comment ([design/ass.md](../design/ass.md)) | Oleh Zubariev |
| 2026-12-05 | 0.3 draft | `UC-CLS-close-review`: extension 2a2 resolves the section through `UC-ASS-assess-review-section` instead of documenting a deferred closure the use case never defines; add `UC-CLS-export-review-artifacts` to Related Use Cases ([design/cls.md](../design/cls.md)) | Oleh Zubariev |

---

## 1. Introduction

### 1.1 Purpose

This document defines the primary goals users can accomplish with RevView/OMNI in enough detail for implementation and testing. It translates the vision and scope into operational use cases that describe how an author prepares a review, how a reviewer receives and evaluates it, and how the system retains evidence for later audit review.

### 1.2 Scope

This document covers the feature areas identified in [vision-and-scope.md](vision-and-scope.md): review initiation, context assembly, diff and source preparation, checklist mapping, integrity validation, review notification, export of existing review records and checklists, and evidence retention. It does not cover production deployment beyond the internal system boundary or details of a final production network configuration.

---

## 2. Use Case Template

**UC ID and Name.** The identifier plus a concise name stating the value this use case provides to a user.

**Created By** and **Date Created.** Who wrote it and when.

**Primary and Secondary Actors.** The initiator and supporting participants in the interaction.

**Trigger.** The event that begins the use case.

**Description.** The reason for and outcome of the use case.

**Preconditions.** Facts that must already be true before the use case starts.

**Postconditions.** The state of the system at successful completion.

**Main Success Scenario.** The actor and system steps under expected conditions.

**Extensions.** Alternative acceptable paths and expected error handling.

**Priority.** Implementation priority.

**Frequency of Use.** Estimated usage rate.

**Business Rules.** The `BR-*` identifiers that govern the behavior.

**Associated Information.** Data fields, validations, and operational constraints relevant to the use case.

**Related Use Cases.** Other use cases this one depends on or is invoked by.

**Assumptions.** Conditions assumed to be true during execution.

**Open Issues.** Missing details that should be confirmed with the client.

---

## 3. Use Case List

| Area code | Feature area | Use cases |
|---|---|---|
| `REV` | Review package creation and validation | `UC-REV-create-review`, `UC-REV-assemble-materials`, `UC-REV-validate-package` |
| `NOT` | Review notification and coordination | `UC-NOT-notify-reviewers` |
| `ASS` | Reviewer assessment and findings | `UC-ASS-assess-review-section`, `UC-ASS-record-findings` |
| `CLS` | Review closure and evidence retention | `UC-CLS-close-review`, `UC-CLS-export-review-artifacts` |

---

## 4. Use Cases

The export use case below is a proposed elaboration of `FR-EXPORT-legacy-format`, subject to team and client review. Export roles, templates, and incomplete-record handling remain open; the Business Rules fields cite the rules currently defined in [business-rules.md](business-rules.md).

**Package organization:** The [2026-11-06 client answers](client-meeting/client-interview-2026-11-06.md#5-what-is-hard-about-it) revise `BR-review-package-required` and `BR-review-nine-parts`. One package contains one Review Checklist with Platform tabs, one Review Record, and up to nine Diffs. Whether the existing assessment term “review section” means a Platform tab remains open (`OI-45`); no assessment workflow is redefined here.

### `UC-REV-create-review`: Create a review package

**UC ID and Name:** `UC-REV-create-review`: Create a review package
**Created By:** Cong Le
**Date Created:** 2026-09-25
**Primary Actor:** Author
**Secondary Actors:** Reviewer, Moderator, Jira
**Trigger:** The Author chooses to start a formal review for a software change.
**Description:** The Author creates a review package for a specific change, selects the affected Platforms, and begins the review-preparation workflow.

**Preconditions:**

- PRE-1. The Author is authenticated and authorized to create review packages for the selected project or platform.
- PRE-2. A Jira ticket or equivalent change record exists for the software change under review.
- PRE-3. The Platform choices and Review Checklist template have been defined in the system configuration or review template.

**Postconditions:**

- POST-1. A review package record exists with a unique identifier, author, change context, and affected Platforms.
- POST-2. The review package is ready for material assembly and validation.

**Main Success Scenario:**

1. The Author sees Jira Ticket tiles on the dashboard, selects a ticket tile, and presses **Review**.
   See `OI-57` for ticket scope and filters and `OI-58` for tile and detail panel fields.
2. The system displays the Platform choices (shared, alpha, beta) and the Review Checklist template for the review scope.
3. The Author selects the affected Platforms and confirms the review metadata.
4. The system creates one Review Record for the package and assigns a unique review identifier.
5. The system begins collection of ticket data, affected files, repository references, and relevant diff information.
6. The system stores the review state as “In preparation” and displays the package to the Author.
7. Use case ends.

**Extensions:**

- **1a. The change record is missing or incomplete:**
    - 1a1. The system identifies the missing Jira ticket or description.
    - 1a2. The Author corrects the change reference and returns to step 1.
- **1b. Jira is unavailable:**
    - 1b1. The dashboard reports that Jira is unavailable and offers **Enter Manually**.
    - 1b2. The Author chooses **Enter Manually** and supplies the change reference and context once the allowed fields and verification rules are confirmed under `OI-59`.
    - 1b3. The system identifies the change context as manually entered, records Jira evidence as unavailable, and resumes at step 2.
- **3a. The Author chooses a Platform not supported by the configuration:**
    - 3a1. The system rejects the invalid selection and lists valid options.
    - 3a2. The Author chooses a valid combination and resumes at step 3.

**Priority:** High
**Frequency of Use:** Frequent; each review begins with this flow.
**Business Rules:** `BR-review-package-required`, `BR-review-nine-parts`

**Associated Information:**

| Property name | Data type | Validation rule | Security or access concerns | Glossary reference |
|---|---|---|---|---|
| review_id | String | Required; unique within project | Author and reviewer access only | Review record |
| platforms | Array[String] | Required; affected Platforms drawn from shared, alpha, beta | Restricted to approved engineering groups | Platform |
| project_ticket | String | Required; Jira Ticket key selected on the dashboard or entered manually | Access limited to project participants | Jira ticket |

**Related Use Cases:** `UC-REV-assemble-materials`: Assemble review materials.
**Source:** [2026-11-13 client prototype walkthrough](client-meeting/client-interview-2026-11-13.md#6-what-already-works).
**Open Issues:** The file-to-Platform rule (`OI-32`), checklist template delivery (`OI-44`), and meaning of review section (`OI-45`) remain open.
See `OI-57` through `OI-59` for the dashboard and manual-entry decisions.

---

### `UC-REV-assemble-materials`: Assemble review materials

**UC ID and Name:** `UC-REV-assemble-materials`: Assemble review materials
**Created By:** Cong Le
**Date Created:** 2026-09-25
**Primary Actor:** author
**Secondary Actors:** Jira, SVN, Jenkins
**Trigger:** A review package is created and the system begins package assembly.
**Description:** The system gathers the change context, file list, SVN revisions, repository links, diff information, and build/test data needed for review.

**Preconditions:**

- PRE-1. A review package exists in the “In preparation” state.
- PRE-2. The author has permission to retrieve change details from Jira, SVN, and build outputs.
- PRE-3. The review package identifies the affected Platforms requiring supporting evidence.

**Postconditions:**

- POST-1. The review package contains one Review Checklist with Platform tabs, one Review Record, Diffs for the Platform and Category combinations touched, and supporting evidence.
- POST-2. Missing or inconsistent material is flagged for correction before publication.

**Main Success Scenario:**

1. The system retrieves the associated Jira ticket and change context for the review.
2. The system queries SVN for the Changed Files, Revisions, repository links, and diff output.
3. The system groups the Changed Files and source context by Platform and Code/Tools/Tests Category, producing one Diff per combination touched, up to nine.
4. The system checks whether the selected sections require Jenkins build or test information.
5. The system attaches one Review Checklist spreadsheet with Platform tabs (shared, alpha, beta), without a Code/Tools/Tests Category split, and one Review Record without a Platform split.
6. The system stores the assembled materials in the review package and marks it as “Materials assembled.”
7. Use case ends.

**Extensions:**

- **2a. SVN information is incomplete or missing:**
    - 2a1. The system records the missing file or revision and alerts the author.
    - 2a2. The author corrects the source information or selects a valid alternate change set.
- **4a. The selected section requires build output but no Jenkins result is available:**
    - 4a1. The system marks the item as “Pending build validation.”
    - 4a2. The author requests or triggers the build and resumes the assembly process once the result is available.
- **5a. The Review Checklist template is not available:**
    - 5a1. The system shows a warning and keeps the package in an incomplete state.
    - 5a2. The author confirms the template or requests a missing form before continuing.

**Priority:** High
**Frequency of Use:** Frequent; executed for every review package.
**Business Rules:** `BR-review-package-required`, `BR-svn-diff-required`, `BR-diff-checklist-match`

**Associated Information:**

| Property name | Data type | Validation rule | Security or access concerns | Glossary reference |
|---|---|---|---|---|
| file_list | Array[FileRef] | At least one file required for a code review | Project-scoped access only | Repository |
| revision_number | String | Required for each changed file when available | Restricted to project participants | Revision number |
| diffs | Array[Diff] | One per Platform and Code/Tools/Tests Category touched, up to nine; covers the Changed Files | Sensitive source information | Diff |
| build_status | Enum | Optional unless the review section requires build evidence | Restricted to authorized engineering users | Build |
| checklist_template | String | One spreadsheet template with Platform tabs; no Category split | Role-based access to review records | Review Checklist |

**Related Use Cases:** `UC-REV-create-review`, `UC-REV-validate-package`
**Assumptions:** SVN and Jenkins remain the authoritative data sources for the review package.
**Open Issues:** File classification (`OI-32`), template delivery (`OI-44`), and the meaning of review section (`OI-45`) remain open. Jenkins evidence selection is tracked in `OI-33` and `OI-34`.

---

### `UC-REV-validate-package`: Validate review package completeness

**UC ID and Name:** `UC-REV-validate-package`: Validate review package completeness
**Created By:** Cong Le
**Date Created:** 2026-09-25
**Primary Actor:** author
**Secondary Actors:** system, reviewer
**Trigger:** The assembled review package is ready for review publication.
**Description:** The system checks that the Review Checklist and its Platform tabs, the Review Record, file descriptions, Revision references, Diff coverage, and checklist items are present before the review is sent to reviewers.

**Preconditions:**

- PRE-1. A review package exists with assembled materials and identified affected Platforms.
- PRE-2. The author has completed all required package entry fields, or the system has identified the specific missing items.

**Postconditions:**

- POST-1. The review package is either marked as ready for review or returned to the author for correction.
- POST-2. All validation warnings are recorded in the review log for traceability.

**Main Success Scenario:**

1. The author requests validation of the assembled review package.
2. The system checks for one Review Checklist with the Platform tabs needed for the affected Platforms, and one Review Record without a Platform split.
3. The system checks for missing file descriptions, missing revision numbers, incomplete diff coverage, or missing build/test evidence.
4. The system checks that the Review Checklist uses the required template and that its Platform tabs list the same Changed Files as the Diffs for those Platforms, without splitting the checklist by Code/Tools/Tests Category.
5. The system marks the package as valid and ready for reviewer notification.
6. Use case ends.

**Extensions:**

- **2a. The Review Checklist, a required Platform tab, or the Review Record is missing:**
    - 2a1. The system identifies the missing artifact or tab and blocks publication.
    - 2a2. The author supplies the missing artifact or tab, or confirms an intentional exception.
- **3a. Diff coverage is incomplete:**
    - 3a1. The system lists the files excluded from the diff and warns the author.
    - 3a2. The author updates the review package or documents the reason for exclusion.
- **5a. Validation finds unresolved issues:**
    - 5a1. The system keeps the package in a draft or corrective state.
    - 5a2. The author fixes the issues and re-runs validation.

**Priority:** High
**Frequency of Use:** Frequent; each review is validated before publication.
**Business Rules:** `BR-review-package-required`, `BR-diff-checklist-match`, `BR-review-nine-parts`

**Associated Information:**

| Property name | Data type | Validation rule | Security or access concerns | Glossary reference |
|---|---|---|---|---|
| validation_status | Enum | Required; values: valid, incomplete, blocked | Author and moderator access only | Review record |
| missing_items | Array[String] | Optional but shown for incomplete reviews | Restricted to authorized reviewers and authors | Review Package |
| validation_log | Text | Required for issues and remediation steps | Audit access only | Audit |

**Related Use Cases:** `UC-REV-assemble-materials`, `UC-NOT-notify-reviewers`
**Assumptions:** The required Review Checklist template is defined by the internal review configuration.
**Open Issues:** Platform-specific checklist criteria and templates (`OI-44`), review-section terminology (`OI-45`), and Platform-specific content within the single Review Record (`OI-46`) remain unconfirmed. The existing intentional-exception path does not define who may authorize an exception or which omissions it can cover; this remains a client question (`OI-47`).

---

### `UC-NOT-notify-reviewers`: Notify reviewers

**UC ID and Name:** `UC-NOT-notify-reviewers`: Notify reviewers
**Created By:** Cong Le
**Date Created:** 2026-09-25
**Primary Actor:** author
**Secondary Actors:** reviewer, system
**Trigger:** The review package is validated and ready for assessment.
**Description:** The system notifies the assigned reviewers that the review package is ready and provides access to the same evidence package used for assessment.

**Preconditions:**

- PRE-1. The review package has passed validation.
- PRE-2. At least one reviewer has been assigned to the review or the assignment list is available in the system.

**Postconditions:**

- POST-1. Each assigned reviewer receives a notification that a review is ready.
- POST-2. The review package remains accessible for assessment until closure or reassignment.

**Main Success Scenario:**

1. The author submits the review package for reviewer access.
2. The system verifies the package status is ready for review.
3. The system identifies the assigned reviewers and notification method.
4. The system sends the review invitation or notification with a link to the package and summary of required sections.
5. The system records the time and outcome of the notification as part of the review history.
6. Use case ends.

**Extensions:**

- **3a. No reviewer is assigned:**
    - 3a1. The system requests the author to choose or assign at least one reviewer.
    - 3a2. The author assigns a reviewer and resumes at step 4.
- **4a. Notification delivery fails:**
    - 4a1. The system logs the failure and flags the review as not yet notified.
    - 4a2. The author retries delivery or uses an alternate notification channel.

**Priority:** High
**Frequency of Use:** Frequent; occurs for each review once ready for assessment.
**Business Rules:** `BR-review-package-required`

**Associated Information:**

| Property name | Data type | Validation rule | Security or access concerns | Glossary reference |
|---|---|---|---|---|
| reviewer_list | Array[String] | At least one reviewer required for a live review | Restricted to review participants | Reviewer |
| notification_time | DateTime | Required when sent | Audit and internal operational visibility | Review artifact |
| review_status | Enum | Required; transitions to “Notified” | Access restricted to participants | Review record |

**Related Use Cases:** `UC-REV-validate-package`, `UC-ASS-assess-review-section`
**Assumptions:** Email or another internal notification channel is available for the review participants.
**Open Issues:** The exact assignment model and coordinator role still need definition with the sponsor.

---

### `UC-ASS-assess-review-section`: Assess a review section

**UC ID and Name:** `UC-ASS-assess-review-section`: Assess a review section
**Created By:** Cong Le
**Date Created:** 2026-09-25
**Primary Actor:** reviewer
**Secondary Actors:** author, system
**Trigger:** A reviewer opens a review package and starts evaluating one section.
**Description:** The reviewer examines the application’s assembled review materials for a specific platform section and records whether the section passes, fails, or needs follow-up based on checklist criteria and source evidence.

**Preconditions:**

- PRE-1. The reviewer is authenticated and authorized to access the review package.
- PRE-2. The review has been notified and is currently open for assessment.
- PRE-3. The review section has applicable evidence and an associated checklist template.

**Postconditions:**

- POST-1. The reviewer has recorded a result for the assessed section.
- POST-2. The package reflects the current reviewer assessment outcome and any required findings.

**Main Success Scenario:**

1. The reviewer opens the review package and selects a section to assess.
2. The system displays the checklist criteria, changed-file context, source references, and any build/test data that apply to that section.
3. The reviewer reviews the evidence and evaluates the section against the checklist criteria.
4. The reviewer records the result and adds comments or references to the relevant file, line, or checklist item when needed.
5. The system saves the assessment result and updates the review progress status.
6. The reviewer may start a separate assessment for another applicable section.
7. Use case ends.

**Extensions:**

- **3a. The evidence is incomplete or stale:**
    - 3a1. The system alerts the reviewer that the package is missing supporting material or may be out of date.
    - 3a2. The reviewer informs the author or requests a correction before continuing.
- **4a. The review reveals a defect or issue:**
    - 4a1. The reviewer creates a finding tied to the relevant checklist item, file, and line reference.
    - 4a2. The system records the finding and updates the review as needing follow-up.
- **5a. The reviewer submits an incomplete assessment:**
    - 5a1. The system saves what was entered and keeps the section unresolved, which prevents closure under `UC-CLS-close-review` extension 2a.
    - 5a2. The reviewer completes the missing entries or marks the section as deferred, giving a reason. A deferred section remains unresolved.

**Priority:** High
**Frequency of Use:** Frequent; each review section is assessed by one or more reviewers.
**Business Rules:** `BR-reviewer-assessment-based-on-checklist`, `BR-ai-human-override`

**Associated Information:**

| Property name | Data type | Validation rule | Security or access concerns | Glossary reference |
|---|---|---|---|---|
| section_result | Enum | Required to resolve the section; values: pass, fail, needs follow-up, deferred (deferred requires a reason and leaves the section unresolved) | Reviewer-only edit; author may view | Review section |
| checklist_answers | Enum per Changed File and Checklist Item | Values Y, N, N/A (Compliant, Not compliant, Not applicable); every answer required before pass, fail, or needs follow-up | Reviewer-only edit; author may view | Compliance Result |
| checklist_reference | String | Required when the result is based on a checklist item | Access limited to project participants | Review checklist |
| file_reference | String | Optional but required when recorded against a file | Scope limited by project permissions | Repository |
| line_reference | String | Optional; valid when file reference exists | Restricted to the review package participants | Review artifact |

**Related Use Cases:** `UC-NOT-notify-reviewers`, `UC-ASS-record-findings`, `UC-CLS-close-review`
**Assumptions:** Reviewers use the checklist and supporting evidence as the ground truth for evaluation.
**Open Issues:** The exact reviewer workflow for multiple-reviewer signoff and re-opened reviews still needs client confirmation.

---

### `UC-ASS-record-findings`: Record review findings

**UC ID and Name:** `UC-ASS-record-findings`: Record review findings
**Created By:** Cong Le
**Date Created:** 2026-09-25
**Primary Actor:** reviewer
**Secondary Actors:** author, system
**Trigger:** The reviewer identifies a defect, issue, or required change during section assessment.
**Description:** The reviewer records the finding with context, references, and required follow-up so the author can address it and the review record reflects the issue accurately.

**Preconditions:**

- PRE-1. The review section is open for assessment and the reviewer has the necessary evidence.
- PRE-2. The finding is connected to a specific checklist item, file, or code location when applicable.

**Postconditions:**

- POST-1. The review package contains a logged finding with supporting reference information.
- POST-2. The author receives visibility into the finding and the review remains open until resolution or disposition.

**Main Success Scenario:**

1. The reviewer identifies a problem or required follow-up during assessment.
2. The system asks for the checklist item, file reference, and description of the finding.
3. The reviewer enters the issue description and any supporting evidence or line references.
4. The system records the finding and associates it with the review package and selected section.
5. The system marks the review as requiring author follow-up.
6. Use case ends.

**Extensions:**

- **2a. The reviewer does not know the exact file or line:**
    - 2a1. The system allows a general finding description but prompts for as much traceable evidence as possible.
    - 2a2. The reviewer supplies what is available and continues.
- **3a. The issue is duplicate of an existing finding:**
    - 3a1. The system suggests a matching finding and allows merger with the existing record.
    - 3a2. The reviewer confirms or edits the merged entry.
- **5a. The author disputes the finding:**
    - 5a1. The system keeps the finding and its disposition visible in the review record.
    - 5a2. The review remains open until the issue is resolved or formally closed.

**Priority:** High
**Frequency of Use:** Moderate; each review may generate multiple findings.
**Business Rules:** `BR-reviewer-assessment-based-on-checklist`, `BR-ai-human-override`

**Associated Information:**

| Property name | Data type | Validation rule | Security or access concerns | Glossary reference |
|---|---|---|---|---|
| finding_id | String | Required; unique within review | Restricted to review participants | Review artifact |
| finding_description | Text | Required | Access limited to review participants | Review Comment |
| severity | Enum | Optional; if used, must be defined by policy | Restricted to internal reviewer roles | Review record |
| resolution_status | Enum | Required after author response | Audit visibility | Review artifact |

**Related Use Cases:** `UC-ASS-assess-review-section`, `UC-CLS-close-review`
**Assumptions:** Findings are recorded as part of the review process and may remain open until resolved.
**Open Issues:** The exact disposition workflow for disputed findings is not yet defined.

---

### `UC-CLS-close-review`: Close a review and retain evidence

**UC ID and Name:** `UC-CLS-close-review`: Close a review and retain evidence
**Created By:** Cong Le
**Date Created:** 2026-09-25
**Primary Actor:** moderator or author
**Secondary Actors:** reviewer, system
**Trigger:** The review package has been assessed, follow-up is complete, and closure is authorized.
**Description:** The system records the final review outcome, archives the assembled evidence for audit or later inspection, and marks the review as closed.

**Preconditions:**

- PRE-1. The review package has been assessed and all mandatory sections have a disposition.
- PRE-2. Any required findings have been addressed or formally accepted as unresolved under the review policy.
- PRE-3. The closure action is performed by an authorized user.

**Postconditions:**

- POST-1. The review is marked closed in the system.
- POST-2. A retained evidence package and final record are available for audit or review follow-up.

**Main Success Scenario:**

1. The moderator or author initiates closure for the review package.
2. The system checks whether all required sections have a complete disposition and whether all major findings are addressed or accepted.
3. The system captures the final review outcome and summary of findings.
4. The system archives the review package, checklist records, supporting evidence, and metadata for retention.
5. The system marks the review as closed and records the timestamp and user who closed it.
6. Use case ends.

**Extensions:**

- **2a. A required section remains incomplete:**
    - 2a1. The system prevents closure and identifies the incomplete section.
    - 2a2. A Reviewer resolves the section under `UC-ASS-assess-review-section`, where a section left unresolved is marked deferred with its reason; the review stays open until then, and the moderator or author initiates closure again.
- **3a. Review findings remain unresolved:**
    - 3a1. The system records the unresolved findings with their status.
    - 3a2. The review may remain open or be closed with formal disposition, depending on policy.
- **4a. Evidence retention is unavailable:**
    - 4a1. The system logs the storage failure and keeps the review in a closure-pending state.
    - 4a2. The authorized user resolves the retention issue before the final close.

**Priority:** Medium
**Frequency of Use:** Moderate; occurs when a review is complete.
**Business Rules:** `BR-review-package-required`, `BR-review-package-exportable`

**Associated Information:**

| Property name | Data type | Validation rule | Security or access concerns | Glossary reference |
|---|---|---|---|---|
| final_status | Enum | Required; values: pass, fail, closed-with-findings | Restricted to authorized roles | Review record |
| closure_timestamp | DateTime | Required | Internal audit access | Audit |
| evidence_package | Attachment | Required for retained review evidence | Sensitive operational data | Review artifact |
| closure_user | String | Required | Access limited to authorized internal roles | Moderator |

**Related Use Cases:** `UC-ASS-record-findings`, `UC-ASS-assess-review-section`, `UC-CLS-export-review-artifacts`
**Assumptions:** The organization maintains a formal policy for recording review outcomes and retained evidence.
**Open Issues:** The exact closure criteria and required retention period still need sponsor confirmation.

---

### `UC-CLS-export-review-artifacts`: Export review artifacts to SVN

**UC ID and Name:** `UC-CLS-export-review-artifacts`: Export review artifacts to SVN
**Created By:** Ralph Castilleja (proposed revision)
**Date Created:** 2026-09-28
**Primary Actor:** Author (provisional; see `OI-48`)
**Secondary Actors:** Reviewer, Moderator, SVN
**Trigger:** An authorized participant requests an export from an existing review package.
**Description:** The system generates Sumalee's Excel Review Checklist and Word Review Record from the established templates and commits both documents with the corresponding Diff files to SVN.
**Source:** [2026-11-20 client email summary](client-meeting/client-email-2026-11-20.md).

**Preconditions:**

- PRE-1. An eligible review package exists and the participant is authorized to export it.
- PRE-2. The review package identifies the ticket and contains the Diff files for the change under review.

**Postconditions:**

- POST-1. The Excel Review Checklist, Word Review Record, and corresponding Diff files are committed together to `reviews/<ticket>/` in SVN, where `<ticket>` is the ticket key.
- POST-2. The export preserves the review state and its recorded assessments.
- POST-3. The system audits the export outcome with the authenticated actor, action, review identifier, result, and UTC time, excluding sensitive artifact content, per [architecture section 8.2.9](../design/architectural-design.md#82-other-concepts).

**Main Success Scenario:**

1. The participant opens an existing review package and requests an export.
2. The system checks export eligibility and verifies that both templates are available.
3. The system validates the ticket key and confirms that the review contains at least one Changed File and the corresponding Diff.
   The system populates one Excel Review Checklist with Platform tabs and one Word Review Record using the review's stored evidence and Reviewer entries, as mapped below.
4. The system commits both documents and all corresponding Diff files together to `reviews/<ticket>/` through the Integration Gateway's SVN adapter.
5. The system reports the SVN location and committed revision to the participant, lets the participant open each committed file, and audits the successful export.

**Extensions:**

- **2a. The participant or review package is ineligible for export:**
    - 2a1. The system reports that export is unavailable and stops the request.
- **2b. A template is missing:**
    - 2b1. The system identifies what is missing and stops the export before committing any files.
- **3a. Required export fields are missing:**
    - 3a1. The system requires a ticket key and at least one Changed File with its corresponding Diff.
    - 3a2. If any of those requirements is unmet, the system identifies what is missing and stops the export.
    - 3a3. The participant may retry after supplying the missing data.
    - 3a4. Reviewer fields may be blank. An export can proceed before assessment is recorded, subject to state eligibility under `OI-40`.
- **3b. Document generation fails:**
    - 3b1. The system reports the generation failure and stops the export before committing any files.
- **4a. SVN is unavailable or the commit fails:**
    - 4a1. The system reports SVN as unavailable or reports the commit failure, as applicable.
    - 4a2. The system reports success only after confirming the SVN commit.
- The system audits each unsuccessful export attempt per architecture section 8.2.9.

**Priority:** High.
**Frequency of Use:** To be measured or confirmed with the client.
**Business Rules:** `BR-review-package-exportable`, `BR-diff-checklist-match`, `BR-review-nine-parts`.

**Export field ownership:**

| Source | Fields | Population rule |
|---|---|---|
| SVN | File name, SVN link, revision, last author, repository | Fill automatically from the SVN evidence associated with each changed file under review. |
| Jenkins | Jenkins build | Fill automatically from the Jenkins Build linked to the review package. |
| Reviewer | Checklist responses and dispositions, Reviewer comments, and findings | Carry forward Reviewer entries where the template provides the corresponding field. Leave fields without a Reviewer entry blank. |

The system marks unavailable SVN or Jenkins evidence as unavailable and applies required-field validation before committing the export.
Exact template columns and cells remain open under `OI-41`.
Ownership of other Review Record fields listed in `BR-review-record-fields` remains subject to client confirmation.

**Related Use Cases:** `UC-REV-create-review`, `UC-REV-assemble-materials`, `UC-ASS-assess-review-section`, `UC-ASS-record-findings`, `UC-CLS-close-review`.
**Open Issues:** See [OPEN-ISSUES.md](OPEN-ISSUES.md) for export roles (`OI-48`), eligible review states (`OI-40`), template delivery and detailed field mapping (`OI-41`, `OI-44`, `OI-46`), export timestamps or version identifiers (`OI-42`), draft export (`OI-43`), and repeat exports to an existing ticket folder (`OI-64`).

---

## Working these with your agent

This use-case set is intentionally grounded in the project brief and the review workflow documented in the concept note. The next useful step is to test these against the client’s actual process by verifying the review sections, role names, and notification model. Any mismatches should be captured as issues and moved into [OPEN-ISSUES.md](OPEN-ISSUES.md).

The key verification question is straightforward: if a stakeholder reads each main success scenario aloud, do they recognize the same review flow they perform today, but with the repetitive manual work removed? If the answer is “yes,” the use cases reflect real behavior. If the answer is “not quite,” the missing details belong in the open issues list before implementation begins.
