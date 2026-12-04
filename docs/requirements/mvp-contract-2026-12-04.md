# RevView/OMNI MVP contract - frozen 2026-12-04

## Status

This document freezes the approved Minimum Viable Product contract for implementation.

It is governed by the [MVP assumption approval](mvp-assumption-approval-2026-12-04.md).

The contract is frozen as of 2026-12-04.

Any change to behavior, data, integration boundaries, required artifacts, or acceptance criteria must be recorded as a change to this contract before implementation begins.

## Product outcome

The MVP reduces manual review preparation by creating a Review Package from a Jira Ticket or an approved manual fallback, assembling SVN and Jenkins evidence, presenting one Unified Review Workspace, supporting human assessment, and retaining the exported evidence package.

The MVP does not replace Jira, SVN, Jenkins, the Review Checklist, or the Review Record.

## In-scope workflow

1. The Author opens the Jira Ticket dashboard.
   The dashboard lists open Jira Tickets that the Author may review and supports Owner and Status filters.

2. The Author selects a ticket tile and presses Review.
   A tile shows the ticket key, title, status, and owner.
   The detail view shows the description, assignee, priority, Platforms, and last update.

3. If Jira is unavailable, the Author uses Enter Manually.
   The Author supplies the ticket key, title, description, and change context.
   The package records Jira as unavailable.

4. The system persists the Jira Ticket snapshot.
   The snapshot contains the ticket key, title, description, status, linked requirements, priority, assignee, and relevant dates.

5. The system finds the SVN branch using the ticket key or SKU in the branch name.
   An exact match is selected automatically.
   The Author chooses or corrects the branch when no branch or multiple branches match.

6. The system lists Changed Files and generates Diffs through the Integration Gateway.
   Repository paths determine Platform and Code/Tools/Tests classification in the MVP.

7. The system discovers Jenkins builds for the ticket or branch.
   Builds are shown with the most recent first, and the Author selects the build to attach.
   Unavailable or missing evidence is reported as unavailable and never as passing.

8. The Unified Review Workspace shows the ticket context, source code, Changed Files, Diffs, Review Checklist, comments, and build status in one place.

9. The system pre-fills fields that can be determined from Jira, SVN, and Jenkins.
   Reviewer judgement fields remain blank or editable for the Reviewer.

10. Basic AI Assistance may draft file-change descriptions, summarize Diffs, and flag simple formatting or compliance concerns.
    A human reviewer must accept or correct every AI result.

11. The system validates package completeness before review readiness.
    An export requires a ticket key, at least one Changed File, and the Diff for that Changed File.
    Every applicable review section requires its configured Jenkins evidence before validation can pass.

12. The system sends the configured review notifications.
    Notifications include review start, new comments or findings, and review closure.

13. The Author prepares the package and the Moderator closes it.
    Closure validates dispositions and findings, records closure, generates the review package, and moves the Jira Ticket to `In Close Out`.

14. Export produces the Excel Review Checklist and Word Review Record.
    The Excel artifact uses the approved Platform tabs.
    The Word artifact is one record without a Platform split.
    Both artifacts and the Diffs are committed through the SVN adapter under `reviews/<ticket>/`.
    A repeat export creates one new SVN revision and preserves earlier revisions.

## Integration boundary

The application reaches Jira, SVN, and Jenkins only through the Integration Gateway adapters.

Development and automated tests use sandbox services and synthetic data.

The MVP must report integration failures with stable safe error codes and must distinguish unavailable evidence from empty or passing evidence.

## Required evidence fields

The following fields are integration-populated when their source is available:

- File name.
- SVN link.
- SVN revision.
- Last author.
- Repository.
- Linked Jenkins build.

The following remain reviewer-entered or reviewer-controlled:

- Judgement-based checklist answers.
- Findings and dispositions.
- Reviewer comments.
- Acceptance or correction of AI assistance.

## Explicit exclusions

The MVP does not include an administration console for changing review rules or Platform mappings.

The MVP does not include automatic Jenkins build triggering.

The MVP does not include production-system configuration or production credentials.

The MVP does not include advanced AI decision support or automatic approval of review findings.

The MVP does not define unresolved client choices such as exact template cell mapping, notification service configuration, identity-provider protocol, AI provider and data policy, role overlap permissions, export-state policy, or template recovery authority.

## Acceptance gate

The MVP is contract-complete when the following end-to-end path passes with synthetic sandbox data:

1. An Author filters the dashboard, selects a ticket tile, and starts a review.
2. The Jira snapshot, SVN branch, Changed Files, Diffs, and selected Jenkins build are visible in the workspace.
3. The application shows unavailable evidence explicitly when an integration is unavailable.
4. A Reviewer can complete judgement fields, record findings, and leave no required export field ambiguous.
5. The Moderator can close the review and produce the Excel checklist, Word record, and Diffs in one SVN revision.
6. A second export creates a new SVN revision while preserving the first revision.
7. The Jira Ticket is moved to `In Close Out` after successful closure.

## Change control

A proposed change must identify the affected contract statement, use case, business rule, interface, data field, test, and acceptance criterion.

The change record must state whether existing Review Packages remain compatible or require migration.

No implementation change may silently broaden this MVP contract.

## Traceability

- [MVP assumption approval](mvp-assumption-approval-2026-12-04.md)
- [Vision and scope](vision-and-scope.md#43-mvp-scope)
- [Use cases](use-cases.md)
- [Software Requirements Specification](software-requirements-specification.md)
- [Open issues](OPEN-ISSUES.md)
