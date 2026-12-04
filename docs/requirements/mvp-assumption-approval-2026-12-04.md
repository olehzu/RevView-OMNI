# MVP assumption approval - 2026-12-04

## Purpose

This record captures the approved assumptions used to remove implementation blockers for the MVP.

The assumptions refine the concept document and client-meeting requirements where those sources describe intent but do not define an implementable rule.

They are MVP decisions, not a replacement for later client policy, security, or operations decisions.

## Approval

On 2026-12-04, the project sponsor approved the proposed MVP assumptions for implementation and requirements baseline work.

The approval applies to the assumptions listed below.

## Approved MVP assumptions

1. The Jira dashboard lists every open Jira Ticket in the project that the signed-in Author may review.
   The MVP filters are Owner and Status.

2. A dashboard tile shows the ticket key, title, status, and owner.
   The detail view adds assignee, priority, Platforms, last update, and description.

3. When Jira is unavailable, Enter Manually accepts the ticket key, title, description, and change context.
   The package records that Jira evidence was unavailable and does not present the manual values as a Jira read.

4. The Jira snapshot persists the ticket key, title, description, status, linked requirements, priority, assignee, and relevant dates.

5. SVN branch matching uses the ticket key or SKU in the branch name.
   An exact match is selected automatically.
   The Author chooses or corrects the branch when no branch or multiple branches match.

6. Repository paths determine Platform and Code/Tools/Tests classification for changed files in the MVP.
   Author correction of that classification is outside the MVP.

7. Jenkins evidence is discovered for the ticket or branch and shown with the most recent builds first.
   The Author selects the build to attach.
   A missing or unavailable build is reported as unavailable, never as passing.

8. Every applicable review section requires its configured Jenkins evidence before validation can pass.

9. The Author prepares a package and the Moderator closes it.
   Any additional role overlap or permission model remains subject to the open role question.

10. An export requires a ticket key, at least one Changed File, and the Diff for that Changed File.
    Reviewer fields may be blank.

11. The Excel Review Checklist uses the approved Platform tabs.
    The Word Review Record is a single record without a Platform split.
    SVN supplies the file name, SVN link, revision, last author, and repository.
    Jenkins supplies the linked build.
    Reviewer-entered judgement fields remain blank or editable for the Reviewer.

12. If `reviews/<ticket>/` already exists, a repeat export writes the replacement artifacts in one new SVN revision.
    Earlier revisions remain available in SVN.

13. Review closure validates dispositions and findings, generates the review package, records closure, sends the configured notifications, and moves the Jira Ticket to `In Close Out`.

14. Basic AI assistance is limited to drafting file-change descriptions, summarizing Diffs, and flagging simple formatting or compliance concerns.
    A human reviewer remains responsible for accepting or correcting every AI result.

## Still open

The approval does not answer questions that require a concrete external choice or an artifact that has not yet been supplied.

Those questions remain open in `OPEN-ISSUES.md`, including the exact export templates and cell mapping, notification service configuration, identity provider protocol, AI provider and data-handling policy, role overlap permissions, export-state policy, and template recovery authority.

## Traceability

- Concept baseline: `docs/design/architectural-design.md` and `docs/requirements/use-cases.md`.
- Client evidence: `docs/requirements/client-meeting/client-interview-2026-11-13.md` and `docs/requirements/client-meeting/client-email-2026-11-20.md`.
- Question queue: `docs/requirements/OPEN-ISSUES.md`.
