/**
 * The Review Section API calls, grid helpers, and error messages
 * (UC-ASS-assess-review-section; design/ass.md). Field names are the API contract.
 */
import {
  API_UNREACHABLE,
  type ApiError,
  type ApiResult,
  type Fetch,
  request,
} from "../api";
import type { AreaMessages } from "../errors";
import {
  type ChangedFile,
  type Diff,
  type JenkinsBuild,
  type Platform,
  type ReviewPackageStatus,
  reviewPackageMessages,
} from "../rev/reviewPackage";

/** The template's spelling of Compliant, Not compliant, and Not applicable. */
export type ComplianceAnswer = "Y" | "N" | "N/A";
export const ANSWERS: readonly ComplianceAnswer[] = ["Y", "N", "N/A"];

export type SectionResult = "pass" | "fail" | "needs follow-up" | "deferred";
export const RESULTS: readonly SectionResult[] = [
  "pass",
  "fail",
  "needs follow-up",
  "deferred",
];

export type SectionState = "unassessed" | "in progress" | SectionResult;

/** One Reviewer's progress in a section. */
export interface SectionProgress {
  state: SectionState;
  answered: number;
  total: number;
}

export interface ReviewerProgress extends SectionProgress {
  reviewer_identity: string;
}

export interface ReviewSectionSummary {
  platform: Platform;
  /** One per Reviewer who has saved; none means unassessed. */
  assessments: ReviewerProgress[];
}

export interface ReviewSections {
  sections: ReviewSectionSummary[];
  needs_follow_up: boolean;
}

export interface FileAnswers {
  path: string;
  /** Checklist Item name to answer; an item may be absent. */
  answers: Record<string, ComplianceAnswer>;
  comment: string | null;
}

export interface SavedAssessment {
  platform: Platform;
  reviewer_identity: string;
  /** The stored result; `state` says whether it still stands. */
  result: SectionResult | null;
  reason: string | null;
  files: FileAnswers[];
  version: number;
  /** UTC, ISO 8601; the template's Review Date. */
  updated_at_utc: string;
  state: SectionState;
}

export interface SectionAlert {
  kind:
    | "missing_revision"
    | "svn_unavailable"
    | "jenkins_unavailable"
    | "no_build"
    | "no_files";
  detail: string;
}

export interface Gap {
  path: string;
  checklist_item: string;
}

export interface ReviewSectionView {
  platform: Platform;
  status: ReviewPackageStatus;
  checklist_items: string[];
  changed_files: ChangedFile[];
  diffs: Diff[];
  preselected_build: number | null;
  preselected_build_summary: JenkinsBuild | null;
  alerts: SectionAlert[];
  /** The caller's own assessment. */
  assessment: SavedAssessment | null;
  /** The caller's assessment version; 0 when there is none. */
  version: number;
  /** The caller's unanswered file x item pairs. */
  gaps: Gap[];
  /** Every Reviewer's assessment, read-only. */
  assessments: SavedAssessment[];
}

export interface SaveResult {
  assessment: SavedAssessment;
  progress: SectionProgress;
  gaps: Gap[];
  /** False when a final result was asked over a grid with gaps (5a1). */
  result_applied: boolean;
}

export interface AssessmentRequest {
  files: {
    path: string;
    answers: Record<string, ComplianceAnswer>;
    comment: string | null;
  }[];
  result: SectionResult | null;
  reason: string | null;
  version: number;
}

function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

function isProgress(v: unknown): boolean {
  return (
    isObject(v) &&
    typeof v.state === "string" &&
    typeof v.answered === "number" &&
    typeof v.total === "number"
  );
}

function isSavedAssessment(v: unknown): v is SavedAssessment {
  return (
    isObject(v) &&
    typeof v.reviewer_identity === "string" &&
    typeof v.version === "number" &&
    typeof v.state === "string" &&
    typeof v.updated_at_utc === "string" &&
    Array.isArray(v.files) &&
    v.files.every(
      (f) => isObject(f) && typeof f.path === "string" && isObject(f.answers),
    )
  );
}

function isGaps(v: unknown): v is Gap[] {
  return (
    Array.isArray(v) &&
    v.every(
      (g) =>
        isObject(g) &&
        typeof g.path === "string" &&
        typeof g.checklist_item === "string",
    )
  );
}

export function isReviewSections(v: unknown): v is ReviewSections {
  return (
    isObject(v) &&
    typeof v.needs_follow_up === "boolean" &&
    Array.isArray(v.sections) &&
    v.sections.every(
      (s) =>
        isObject(s) &&
        typeof s.platform === "string" &&
        Array.isArray(s.assessments) &&
        s.assessments.every(
          (a) =>
            isProgress(a) &&
            isObject(a) &&
            typeof a.reviewer_identity === "string",
        ),
    )
  );
}

export function isReviewSectionView(v: unknown): v is ReviewSectionView {
  return (
    isObject(v) &&
    typeof v.platform === "string" &&
    typeof v.status === "string" &&
    Array.isArray(v.checklist_items) &&
    v.checklist_items.every((i) => typeof i === "string") &&
    Array.isArray(v.changed_files) &&
    Array.isArray(v.diffs) &&
    Array.isArray(v.alerts) &&
    (v.assessment === null || isSavedAssessment(v.assessment)) &&
    typeof v.version === "number" &&
    isGaps(v.gaps) &&
    Array.isArray(v.assessments) &&
    v.assessments.every(isSavedAssessment)
  );
}

export function isSaveResult(v: unknown): v is SaveResult {
  return (
    isObject(v) &&
    isSavedAssessment(v.assessment) &&
    isProgress(v.progress) &&
    isGaps(v.gaps) &&
    typeof v.result_applied === "boolean"
  );
}

/** A 2xx body of another shape is a failure, never shown as success (section 8.2.1). */
export async function checked<T>(
  pending: Promise<ApiResult<unknown>>,
  guard: (v: unknown) => v is T,
  what: string,
): Promise<ApiResult<T>> {
  const result = await pending;
  if (!result.ok) {
    return result;
  }
  if (guard(result.data)) {
    return { ok: true, data: result.data };
  }
  return {
    ok: false,
    error: {
      code: API_UNREACHABLE,
      message: `The response was not ${what}.`,
      source: null,
    },
  };
}

function sectionsPath(reviewId: string): string {
  return `/review-packages/${encodeURIComponent(reviewId)}/review-sections`;
}

/** Step 1. */
export function listReviewSections(
  reviewId: string,
  fetchFn?: Fetch,
): Promise<ApiResult<ReviewSections>> {
  return checked(
    request("GET", sectionsPath(reviewId), fetchFn),
    isReviewSections,
    "a list of Review Sections",
  );
}

/** Step 2. */
export function getReviewSection(
  reviewId: string,
  platform: Platform,
  fetchFn?: Fetch,
): Promise<ApiResult<ReviewSectionView>> {
  return checked(
    request("GET", `${sectionsPath(reviewId)}/${platform}`, fetchFn),
    isReviewSectionView,
    "a Review Section",
  );
}

/** Steps 4-5. Saving replaces the Reviewer's whole assessment for the section. */
export function saveAssessment(
  reviewId: string,
  platform: Platform,
  body: AssessmentRequest,
  fetchFn?: Fetch,
): Promise<ApiResult<SaveResult>> {
  return checked(
    request(
      "PUT",
      `${sectionsPath(reviewId)}/${platform}/assessment`,
      fetchFn,
      body,
    ),
    isSaveResult,
    "a saved assessment",
  );
}

/** The grid being edited: path to Checklist Item to answer. */
export type Grid = Record<string, Record<string, ComplianceAnswer>>;

/** The grid of a saved assessment, keeping only the current Checklist Items. */
export function gridFrom(
  assessment: SavedAssessment | null,
  items: readonly string[],
): Grid {
  const grid: Grid = {};
  for (const file of assessment?.files ?? []) {
    grid[file.path] = Object.fromEntries(
      Object.entries(file.answers).filter(([item]) => items.includes(item)),
    );
  }
  return grid;
}

/**
 * The unanswered file x item pairs, in file then item order. The page's
 * highlighting is a convenience; the server's `gaps` are authoritative (8.2.5).
 */
export function gridGaps(
  paths: readonly string[],
  items: readonly string[],
  grid: Grid,
): Gap[] {
  return paths.flatMap((path) =>
    items
      .filter((item) => grid[path]?.[item] === undefined)
      .map((item) => ({ path, checklist_item: item })),
  );
}

/** The request body: every file of the section, with its answers and comment. */
export function assessmentRequest(
  paths: readonly string[],
  grid: Grid,
  comments: Record<string, string>,
  result: SectionResult | null,
  reason: string,
  version: number,
): AssessmentRequest {
  return {
    files: paths.map((path) => ({
      path,
      answers: grid[path] ?? {},
      comment: comments[path]?.trim() || null,
    })),
    result,
    reason: reason.trim() || null,
    version,
  };
}

/** `answered/total` and the state, for example `28/30 in progress`. */
export function progressLabel(progress: SectionProgress): string {
  return `${progress.answered}/${progress.total} ${progress.state}`;
}

/** Only pass, fail, and needs follow-up resolve a section (BR-reviewer-assessment-based-on-checklist). */
export function isResolved(state: SectionState): boolean {
  return state === "pass" || state === "fail" || state === "needs follow-up";
}

/** Saving is offered only while the package is "Notified" (PRE-2; a convenience, 8.2.5). */
export function canSave(status: ReviewPackageStatus): boolean {
  return status === "Notified";
}

/** A UTC instant's calendar date in Central Time, `YYYY-MM-DD` (section 8.2.2). */
export function reviewDate(iso: string): string {
  if (!/(?:Z|[+-]\d{2}:?\d{2})$/i.test(iso.trim())) {
    return iso;
  }
  const t = new Date(iso);
  if (Number.isNaN(t.getTime())) {
    return iso;
  }
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/Chicago",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(t);
}

/** Shown when 5a1 saved the grid but not the final result. */
export const RESULT_NOT_APPLIED =
  "Saved, but some checklist answers are missing, so the result was not applied. Complete them, or mark the section deferred with a reason.";

/** The server's text as one sentence ending in one period. */
function sentence(serverMessage: string): string {
  const text = serverMessage.trim().replace(/[.!?]+$/, "");
  return text === "" ? "" : `${text}.`;
}

/** The Error messages table of design/ass.md, for this use case's codes. */
export function assessmentMessages(reviewId: string): AreaMessages {
  return {
    ...reviewPackageMessages(reviewId),
    REVIEW_NOT_OPEN_FOR_ASSESSMENT: () =>
      "This review is not open for assessment. It can be assessed once its Reviewers have been notified.",
    REVIEW_SECTION_NOT_FOUND: () =>
      "This review has no Review Section for that Platform.",
    REVIEW_TEMPLATE_UNAVAILABLE: () =>
      "The Review Checklist template could not be read, so the checklist items cannot be shown. Ask the maintainer to check the template settings.",
    ASSESSMENT_INVALID: (error: ApiError) => {
      const why = sentence(error.message);
      const lead = "The assessment could not be saved";
      return why === "" ? `${lead}.` : `${lead}: ${why}`;
    },
    ASSESSMENT_STALE: () =>
      "This assessment was changed elsewhere since you opened it. Reload it, then make your changes again.",
  };
}

/** What the page does after an error (the table's "Then the page"). */
export type AfterAssessmentError =
  "reload-sections" | "back-to-sections" | "offer-reload" | "keep-form";

export function afterAssessmentError(code: string): AfterAssessmentError {
  switch (code) {
    case "REVIEW_NOT_OPEN_FOR_ASSESSMENT":
      return "reload-sections";
    case "REVIEW_SECTION_NOT_FOUND":
      return "back-to-sections";
    case "ASSESSMENT_STALE":
      return "offer-reload";
    default:
      return "keep-form";
  }
}
