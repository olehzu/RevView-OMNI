/**
 * The finding API calls, helpers, and error messages (UC-ASS-record-findings;
 * design/ass.md). Field names are the API contract.
 */
import type { ApiError, ApiResult, Fetch } from "../api";
import { request } from "../api";
import type { AreaMessages } from "../errors";
import type { Platform } from "../rev/reviewPackage";
import { assessmentMessages, checked } from "./assessment";

export type ResolutionStatus = "open" | "concurred" | "disputed";
export type AuthorPosition = "concur" | "dispute";

/** A Review Comment recorded against a Review Section. */
export interface Finding {
  review_id: string;
  /** `F-<n>`, in creation order within the review. */
  finding_id: string;
  platform: Platform;
  reviewer_identity: string;
  description: string;
  checklist_item: string | null;
  file_path: string | null;
  line: string | null;
  resolution_status: ResolutionStatus;
  author_position: AuthorPosition | null;
  author_response_text: string | null;
  version: number;
  /** UTC, ISO 8601. */
  created_at_utc: string;
  updated_at_utc: string;
}

export interface FindingReferences {
  checklist_item: string | null;
  file_path: string | null;
  line: string | null;
}

export interface RecordFindingRequest extends FindingReferences {
  platform: Platform;
  description: string;
  confirm_new: boolean;
}

/** Only the fields sent change; `null` clears an optional one. */
export interface EditFindingRequest extends Partial<FindingReferences> {
  description?: string;
  version: number;
}

export interface AuthorResponseRequest {
  position: AuthorPosition;
  text: string;
  version: number;
}

function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

function isNullableString(v: unknown): boolean {
  return v === null || typeof v === "string";
}

export function isFinding(v: unknown): v is Finding {
  return (
    isObject(v) &&
    typeof v.finding_id === "string" &&
    typeof v.platform === "string" &&
    typeof v.reviewer_identity === "string" &&
    typeof v.description === "string" &&
    isNullableString(v.checklist_item) &&
    isNullableString(v.file_path) &&
    isNullableString(v.line) &&
    (v.resolution_status === "open" ||
      v.resolution_status === "concurred" ||
      v.resolution_status === "disputed") &&
    isNullableString(v.author_position) &&
    isNullableString(v.author_response_text) &&
    typeof v.version === "number"
  );
}

export function isFindingList(v: unknown): v is { findings: Finding[] } {
  return (
    isObject(v) && Array.isArray(v.findings) && v.findings.every(isFinding)
  );
}

function findingsPath(reviewId: string): string {
  return `/review-packages/${encodeURIComponent(reviewId)}/findings`;
}

function findingPath(reviewId: string, findingId: string): string {
  return `${findingsPath(reviewId)}/${encodeURIComponent(findingId)}`;
}

/** POST-2: the section's findings, ordered by id. */
export async function listFindings(
  reviewId: string,
  platform: Platform,
  fetchFn?: Fetch,
): Promise<ApiResult<Finding[]>> {
  const result = await checked(
    request(
      "GET",
      `${findingsPath(reviewId)}?platform=${encodeURIComponent(platform)}`,
      fetchFn,
    ),
    isFindingList,
    "a list of findings",
  );
  return result.ok ? { ok: true, data: result.data.findings } : result;
}

/** Steps 3-4; 3a1 answers FINDING_POSSIBLE_DUPLICATE unless `confirm_new`. */
export function recordFinding(
  reviewId: string,
  body: RecordFindingRequest,
  fetchFn?: Fetch,
): Promise<ApiResult<Finding>> {
  return checked(
    request("POST", findingsPath(reviewId), fetchFn, body),
    isFinding,
    "a finding",
  );
}

/** 3a2: edit an open finding, or merge a new one's wording into it. */
export function editFinding(
  reviewId: string,
  findingId: string,
  body: EditFindingRequest,
  fetchFn?: Fetch,
): Promise<ApiResult<Finding>> {
  return checked(
    request("PATCH", findingPath(reviewId, findingId), fetchFn, body),
    isFinding,
    "a finding",
  );
}

/** 5a: the Author concurs or disputes. */
export function respondToFinding(
  reviewId: string,
  findingId: string,
  body: AuthorResponseRequest,
  fetchFn?: Fetch,
): Promise<ApiResult<Finding>> {
  return checked(
    request(
      "PUT",
      `${findingPath(reviewId, findingId)}/author-response`,
      fetchFn,
      body,
    ),
    isFinding,
    "a finding",
  );
}

/** Trimmed references, blank as null, as the server stores them. */
export function findingReferences(
  checklistItem: string,
  filePath: string,
  line: string,
): FindingReferences {
  return {
    checklist_item: checklistItem.trim() || null,
    file_path: filePath.trim() || null,
    line: line.trim() || null,
  };
}

/** 2a1: shown while the finding has no file or no line; saving is still allowed. */
export function needsTraceableEvidence(refs: FindingReferences): boolean {
  return refs.file_path === null || refs.line === null;
}

export const TRACEABLE_EVIDENCE_PROMPT =
  "Add the Checklist Item, the file, and the line if you can, so the Author can trace this finding. You can still save it without them.";

/**
 * 3a1: the open findings in the section with the same file and Checklist Item,
 * the server's rule, so the page can offer Edit on each. The server decides.
 */
export function possibleDuplicates(
  findings: readonly Finding[],
  platform: Platform,
  refs: FindingReferences,
): Finding[] {
  const item = refs.checklist_item?.toLowerCase() ?? null;
  return findings.filter(
    (f) =>
      f.platform === platform &&
      f.resolution_status === "open" &&
      f.file_path === refs.file_path &&
      (f.checklist_item?.toLowerCase() ?? null) === item,
  );
}

/**
 * The PATCH body for an edit: the version and only the fields that differ from
 * the stored finding, so an edit of the wording sends no Checklist Item and
 * needs no template.
 */
export function editRequest(
  editing: Finding,
  description: string,
  refs: FindingReferences,
): EditFindingRequest {
  const body: EditFindingRequest = { version: editing.version };
  if (description.trim() !== editing.description) {
    body.description = description;
  }
  for (const key of ["checklist_item", "file_path", "line"] as const) {
    if (refs[key] !== editing[key]) {
      body[key] = refs[key];
    }
  }
  return body;
}

function paragraphs(text: string): string[] {
  return text
    .split(/\n\s*\n/)
    .map((p) => p.trim())
    .filter((p) => p !== "");
}

/**
 * 3a2: the existing wording, then the new, for the Reviewer to confirm or edit.
 * The new text is left out only when it repeats the existing text or one of its
 * paragraphs, never because it appears inside them.
 */
export function mergedDescription(existing: string, added: string): string {
  const extra = added.trim();
  if (extra === "" || extra === existing.trim()) {
    return existing;
  }
  return paragraphs(existing).includes(extra)
    ? existing
    : `${existing}\n\n${extra}`;
}

/** 3a2: both lines, so a merge keeps the new finding's location. */
export function mergedLine(existing: string | null, added: string): string {
  const extra = added.trim();
  if (existing === null || existing.trim() === "") {
    return extra;
  }
  const parts = existing.split(",").map((p) => p.trim());
  return extra === "" || parts.includes(extra)
    ? existing
    : `${existing}, ${extra}`;
}

/** Where a finding points, for example `scheduler.c:40-48`, or `no file`. */
export function findingLocation(finding: FindingReferences): string {
  if (finding.file_path === null) {
    return "no file";
  }
  const name = finding.file_path.split("/").pop() ?? finding.file_path;
  return finding.line === null ? name : `${name}:${finding.line}`;
}

/** Open and disputed findings keep the review needing follow-up (step 5, 5a2). */
export function needsFollowUp(finding: Finding): boolean {
  return (
    finding.resolution_status === "open" ||
    finding.resolution_status === "disputed"
  );
}

/** The server's text without its closing punctuation. */
function clause(serverMessage: string): string {
  let text = serverMessage.trim();
  while (text !== "" && ".!?".includes(text[text.length - 1])) {
    text = text.slice(0, -1);
  }
  return text;
}

function sentence(serverMessage: string): string {
  const text = clause(serverMessage);
  return text === "" ? "" : `${text}.`;
}

/** The Error messages table of design/ass.md, with this use case's codes. */
export function findingMessages(reviewId: string): AreaMessages {
  return {
    ...assessmentMessages(reviewId),
    FINDING_INVALID: (error: ApiError) => {
      const why = sentence(error.message);
      const lead = "The finding could not be saved";
      return why === "" ? `${lead}.` : `${lead}: ${why}`;
    },
    FINDING_POSSIBLE_DUPLICATE: (error: ApiError) => {
      const which = clause(error.message);
      const lead =
        which === ""
          ? "This looks like an existing finding."
          : `This looks like an existing finding: ${which}.`;
      return `${lead} Edit that finding, or save this one as a separate finding.`;
    },
    FINDING_NOT_OPEN: () =>
      "The Author has already responded to this finding, so it can no longer be edited. Record a new finding instead.",
    FINDING_STALE: () =>
      "This finding was changed elsewhere since you opened it. Reload it, then make your changes again.",
    FINDING_NOT_FOUND: () => "That finding no longer exists in this review.",
  };
}

/** What the page does after an error (the table's "Then the page"). */
export type AfterFindingError =
  | "reload-sections"
  | "back-to-sections"
  | "show-duplicates"
  | "reload-findings"
  | "offer-reload"
  | "keep-form";

export function afterFindingError(code: string): AfterFindingError {
  switch (code) {
    case "REVIEW_NOT_OPEN_FOR_ASSESSMENT":
      return "reload-sections";
    case "REVIEW_SECTION_NOT_FOUND":
      return "back-to-sections";
    case "FINDING_POSSIBLE_DUPLICATE":
      return "show-duplicates";
    case "FINDING_NOT_OPEN":
    case "FINDING_NOT_FOUND":
      return "reload-findings";
    case "FINDING_STALE":
      return "offer-reload";
    default:
      return "keep-form";
  }
}
