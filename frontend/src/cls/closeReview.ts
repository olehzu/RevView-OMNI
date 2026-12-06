/**
 * The Closure panel's API calls, error messages, and logic
 * (UC-CLS-close-review; design/cls.md). Field names are the API contract.
 */
import { type ApiError, type ApiResult, type Fetch, request } from "../api";
import { checked, type ReviewSections, isResolved } from "../ass/assessment";
import { type Finding, isFindingList } from "../ass/findings";
import type { AreaMessages } from "../errors";
import {
  type Platform,
  type ReviewPackage,
  reviewPackageMessages,
} from "../rev/reviewPackage";

export type FinalStatus = "pass" | "fail" | "closed-with-findings";

export const FINAL_STATUSES: readonly FinalStatus[] = [
  "pass",
  "fail",
  "closed-with-findings",
];

/** One finding as captured at step 3 (3a1). */
export interface FindingEntry {
  finding_id: string;
  platform: Platform;
  resolution_status: "open" | "concurred" | "disputed";
  author_position: "concur" | "dispute" | null;
}

/** The ClosureRecord; the commit's fields are `null` until "Closed". */
export interface ClosureRecord {
  review_id: string;
  status: "Closure pending" | "Closed";
  final_status: FinalStatus;
  disposition: string | null;
  findings_summary: {
    counts: Record<string, number>;
    findings: FindingEntry[];
  };
  closed_by: string;
  requested_at_utc: string;
  closed_at_utc: string | null;
  folder: string | null;
  folder_link: string | null;
  revision: string | null;
  files: string[] | null;
}

/** What the closer's page showed (design/cls.md, Closure checks). */
export interface Seen {
  findings: { finding_id: string; version: number }[];
  sections: { platform: string; reviewer_identity: string; state: string }[];
}

export interface CloseRequest {
  final_status: FinalStatus;
  disposition: string | null;
  seen: Seen;
}

/** Shown while the review can be closed or retried, and once closed. */
export function showsClosure(pkg: ReviewPackage): boolean {
  return (
    pkg.status === "Notified" ||
    pkg.status === "Closure pending" ||
    pkg.status === "Closed"
  );
}

/** Closing is offered from "Notified", and retrying from "Closure pending"
 * (a convenience; the server decides, section 8.2.5). */
export function canClose(pkg: ReviewPackage): boolean {
  return pkg.status === "Notified" || pkg.status === "Closure pending";
}

/** An open or disputed finding is unresolved; concurred counts as addressed (OI-69). */
export function unresolved(findings: readonly Finding[]): Finding[] {
  return findings.filter(
    (f) => f.resolution_status === "open" || f.resolution_status === "disputed",
  );
}

/** 3a: with an unresolved finding, `pass` is not offered (OI-71, provisional). */
export function finalStatusOptions(
  findings: readonly Finding[],
): FinalStatus[] {
  return unresolved(findings).length > 0
    ? ["fail", "closed-with-findings"]
    : [...FINAL_STATUSES];
}

/** 3a2: the disposition is required, and shown, while a finding is unresolved. */
export function dispositionRequired(findings: readonly Finding[]): boolean {
  return unresolved(findings).length > 0;
}

/** 2a, as a convenience: each section that would block closure, and why. */
export function blockingSections(sections: ReviewSections): string[] {
  return sections.sections.flatMap((s) => {
    if (s.assessments.length === 0) {
      return [`${s.platform}: unassessed`];
    }
    if (s.assessments.length > 1) {
      return [`${s.platform}: assessed by several Reviewers`];
    }
    const state = s.assessments[0].state;
    return isResolved(state) ? [] : [`${s.platform}: ${state}`];
  });
}

/** `seen`, from the same section list and findings the panel shows. */
export function seenFrom(
  sections: ReviewSections,
  findings: readonly Finding[],
): Seen {
  return {
    findings: findings.map((f) => ({
      finding_id: f.finding_id,
      version: f.version,
    })),
    sections: sections.sections.flatMap((s) =>
      s.assessments.map((a) => ({
        platform: s.platform,
        reviewer_identity: a.reviewer_identity,
        state: a.state,
      })),
    ),
  };
}

function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

function isNullableString(v: unknown): boolean {
  return v === null || typeof v === "string";
}

export function isClosureRecord(v: unknown): v is ClosureRecord {
  if (!isObject(v) || !isObject(v.findings_summary)) {
    return false;
  }
  const summary = v.findings_summary;
  return (
    typeof v.review_id === "string" &&
    (v.status === "Closure pending" || v.status === "Closed") &&
    FINAL_STATUSES.includes(v.final_status as FinalStatus) &&
    isNullableString(v.disposition) &&
    isObject(summary.counts) &&
    Array.isArray(summary.findings) &&
    summary.findings.every(
      (f) =>
        isObject(f) &&
        typeof f.finding_id === "string" &&
        typeof f.resolution_status === "string",
    ) &&
    typeof v.closed_by === "string" &&
    typeof v.requested_at_utc === "string" &&
    isNullableString(v.closed_at_utc) &&
    isNullableString(v.folder) &&
    isNullableString(v.folder_link) &&
    isNullableString(v.revision) &&
    (v.files === null ||
      (Array.isArray(v.files) && v.files.every((f) => typeof f === "string")))
  );
}

function closurePath(reviewId: string): string {
  return `/review-packages/${encodeURIComponent(reviewId)}/closure`;
}

/**
 * Closes the review (from "Notified", with a request) or retries retaining its
 * evidence (from "Closure pending", with none). A 2xx body of another shape is a
 * failure, never shown as success (section 8.2.1).
 */
export function closeReview(
  reviewId: string,
  body?: CloseRequest,
  fetchFn?: Fetch,
): Promise<ApiResult<ClosureRecord>> {
  return checked(
    request("POST", closurePath(reviewId), fetchFn, body),
    isClosureRecord,
    "a closure record",
  );
}

export function getClosure(
  reviewId: string,
  fetchFn?: Fetch,
): Promise<ApiResult<ClosureRecord>> {
  return checked(
    request("GET", closurePath(reviewId), fetchFn),
    isClosureRecord,
    "a closure record",
  );
}

/** Every finding of the review, every section, ordered by id. */
export async function listAllFindings(
  reviewId: string,
  fetchFn?: Fetch,
): Promise<ApiResult<Finding[]>> {
  const result = await checked(
    request(
      "GET",
      `/review-packages/${encodeURIComponent(reviewId)}/findings`,
      fetchFn,
    ),
    isFindingList,
    "a list of findings",
  );
  return result.ok ? { ok: true, data: result.data.findings } : result;
}

function sentence(serverMessage: string): string {
  const text = serverMessage.trim().replace(/[.!?;:]+$/, "");
  return text === "" ? "" : `${text}.`;
}

/** Errors after which the review may be "Closure pending": the panel asks the
 * server whether the outcome was saved before choosing the message. */
export const RETENTION_CODES: readonly string[] = [
  "SVN_UNAVAILABLE",
  "SVN_COMMIT_FAILED",
  "EXPORT_TEMPLATE_UNAVAILABLE",
  "REVIEW_TEMPLATE_UNAVAILABLE",
  "EXPORT_INCOMPLETE",
  "EXPORT_GENERATION_FAILED",
];

/**
 * The Closure panel's Error messages table (design/cls.md). `frozen` says
 * whether the review is "Closure pending" after the error: only then is the
 * outcome saved, so only then does the message say so.
 */
export function closureMessages(
  reviewId: string,
  frozen: boolean,
): AreaMessages {
  const retention = (error: ApiError) =>
    frozen
      ? `The outcome is saved, but the evidence could not be retained, so the review is Closure pending: ${sentence(error.message)} Retry closing later; if it keeps failing, ask the maintainer to check the templates and the SVN account's access.`
      : `The review was not closed, and nothing was saved: ${sentence(error.message)}`;
  return {
    ...reviewPackageMessages(reviewId),
    REVIEW_NOT_CLOSABLE: (error) =>
      `${sentence(error.message)} Only a review whose Reviewers have been notified can be closed.`.trim(),
    CLOSURE_SECTIONS_INCOMPLETE: (error) =>
      `The review cannot be closed yet. These sections are not resolved: ${sentence(error.message)}`,
    CLOSURE_INVALID: (error) =>
      `The review could not be closed: ${sentence(error.message)}`,
    CLOSURE_STALE: () =>
      "The findings or section results changed since you opened this page. Check them, then close again.",
    CLOSURE_OUTCOME_FIXED: () =>
      "This review's outcome was already recorded and cannot be changed. Retry closing to finish it.",
    CLOSURE_NOT_FOUND: () => "This review has not been closed.",
    ...Object.fromEntries(RETENTION_CODES.map((code) => [code, retention])),
  };
}

/** What the panel does after an error (the table's "Then the page"). */
export type AfterClosureError =
  | "reload-package"
  | "reload-sections"
  | "reload-sections-and-findings"
  | "reload-closure"
  | "check-pending"
  | "nothing";

export function afterClosureError(code: string): AfterClosureError {
  if (RETENTION_CODES.includes(code)) {
    return "check-pending";
  }
  switch (code) {
    case "REVIEW_NOT_CLOSABLE":
      return "reload-package";
    case "CLOSURE_SECTIONS_INCOMPLETE":
      return "reload-sections";
    case "CLOSURE_STALE":
      return "reload-sections-and-findings";
    case "CLOSURE_OUTCOME_FIXED":
      return "reload-closure";
    default:
      return "nothing";
  }
}
