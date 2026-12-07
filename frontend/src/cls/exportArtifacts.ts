/**
 * The Export panel's API call, error messages, and logic
 * (UC-CLS-export-review-artifacts; design/cls.md). Field names are the API contract.
 */
import {
  API_UNREACHABLE,
  type ApiError,
  type ApiResult,
  apiPath,
  browserFetch,
  type Fetch,
  parseEnvelope,
  request,
  unreachable,
} from "../api";
import type { AreaMessages } from "../errors";
import {
  type ReviewPackage,
  reviewPackageMessages,
} from "../rev/reviewPackage";

/** What a confirmed export reports (step 5). */
export interface ExportResult {
  /** `reviews/<ticket>` */
  folder: string;
  folder_link: string;
  /** The SVN commit's Revision. */
  revision: string;
  /** Checklist, record, then Diffs: the commit's order. */
  files: string[];
}

/** Export is offered only for "Materials assembled" (OI-40; a convenience, section 8.2.5). */
export function canExport(pkg: ReviewPackage): boolean {
  return pkg.status === "Materials assembled";
}

function isExportResult(v: unknown): v is ExportResult {
  if (typeof v !== "object" || v === null || Array.isArray(v)) {
    return false;
  }
  const r = v as Record<string, unknown>;
  return (
    typeof r.folder === "string" &&
    typeof r.folder_link === "string" &&
    typeof r.revision === "string" &&
    Array.isArray(r.files) &&
    r.files.every((f) => typeof f === "string")
  );
}

/**
 * Exports the package to SVN. A 2xx body of another shape is a failure, never
 * shown as success (section 8.2.1, extension 4a2).
 */
export async function exportArtifacts(
  reviewId: string,
  fetchFn?: Fetch,
): Promise<ApiResult<ExportResult>> {
  const result = await request<unknown>(
    "POST",
    `/review-packages/${encodeURIComponent(reviewId)}/export`,
    fetchFn,
  );
  if (!result.ok) {
    return result;
  }
  if (isExportResult(result.data)) {
    return { ok: true, data: result.data };
  }
  return {
    ok: false,
    error: {
      code: API_UNREACHABLE,
      message: "The response was not an export result.",
      source: null,
    },
  };
}

/** The server's text as one sentence ending in one period. */
function sentence(serverMessage: string): string {
  const text = serverMessage.trim().replace(/[.!?]+$/, "");
  return text === "" ? "" : `${text}.`;
}

/**
 * The Error messages table of design/cls.md. REVIEW_PACKAGE_NOT_FOUND and the
 * shared codes read as on the review package page.
 */
export function exportMessages(reviewId: string): AreaMessages {
  return {
    ...reviewPackageMessages(reviewId),
    REVIEW_PACKAGE_NOT_EXPORTABLE: () =>
      "This package can be exported once its materials are assembled.",
    EXPORT_TEMPLATE_UNAVAILABLE: (error: ApiError) =>
      `${sentence(error.message)} Nothing was exported. Ask the maintainer to check the template settings.`.trimStart(),
    EXPORT_INCOMPLETE: (error: ApiError) => {
      const gap = sentence(error.message);
      const lead = "The package cannot be exported yet";
      return gap === "" ? `${lead}.` : `${lead}: ${gap}`;
    },
    EXPORT_GENERATION_FAILED: () =>
      "The review documents could not be generated, so nothing was exported. Try again; if it keeps happening, report the code shown below.",
    SVN_UNAVAILABLE: () =>
      "SVN did not respond, so nothing was exported. Try Export again later.",
    SVN_COMMIT_FAILED: () =>
      "SVN refused the export, so nothing was exported. Ask the maintainer to check the SVN account's access to the review folder.",
  };
}

/** Whether the page reloads the package after an Export error ("Then the page"). */
export function reloadAfterExportError(code: string): boolean {
  return code === "REVIEW_PACKAGE_NOT_EXPORTABLE";
}

/**
 * Fetches one committed file at the export's Revision (step 5). The file comes
 * back as a Blob; a failure keeps the envelope and is read with parseEnvelope,
 * so a JSON error is never saved as the file (design/cls.md).
 */
export async function downloadFile(
  reviewId: string,
  name: string,
  revision: string,
  fetchFn: Fetch = browserFetch,
): Promise<ApiResult<Blob>> {
  const url = apiPath(
    `/review-packages/${encodeURIComponent(reviewId)}/export/files/${encodeURIComponent(name)}?revision=${encodeURIComponent(revision)}`,
  );
  let response: Response;
  try {
    response = await fetchFn(url, { method: "GET" });
  } catch {
    return unreachable("No response came back from the application.");
  }
  if (response.ok) {
    try {
      return { ok: true, data: await response.blob() };
    } catch {
      return unreachable("The file could not be read.");
    }
  }
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    return unreachable();
  }
  const result = parseEnvelope<never>(response.status, body);
  return result.ok
    ? unreachable("The response was not an error envelope.")
    : result;
}

/**
 * Download errors: the export's messages, except that a failed download never
 * says "nothing was exported" after a confirmed export (Error messages table).
 */
export function downloadMessage(reviewId: string): AreaMessages {
  return {
    ...exportMessages(reviewId),
    EXPORT_FILE_NOT_FOUND: () =>
      "That file is not in SVN at this export's Revision. Export again, then open the file.",
    SVN_UNAVAILABLE: () =>
      "SVN did not respond, so the file could not be opened. Try again later.",
  };
}

/**
 * Download errors in the closure view: as `downloadMessage`, except that a closed
 * review cannot be exported again, so a missing file names the closure's
 * Revision and offers no Export (Error messages table).
 */
export function closedDownloadMessage(reviewId: string): AreaMessages {
  return {
    ...downloadMessage(reviewId),
    EXPORT_FILE_NOT_FOUND: () =>
      "That file is not in SVN at this closure's Revision, so it could not be opened.",
  };
}
