import { describe, expect, it } from "vitest";
import { API_UNREACHABLE, type ApiError, type Fetch } from "../api";
import { messageFor } from "../errors";
import type { ReviewPackage, ReviewPackageStatus } from "../rev/reviewPackage";
import {
  canExport,
  type ExportResult,
  exportArtifacts,
  exportMessages,
  reloadAfterExportError,
} from "./exportArtifacts";

// Synthetic Data, shaped like the API contract's example (design/cls.md).
const RESULT: ExportResult = {
  folder: "reviews/TKT-1001",
  folder_link: "https://svn.example.invalid/repo/reviews/TKT-1001",
  revision: "2041",
  files: [
    "TKT-1001 Review Checklist.xlsx",
    "SYNCO-PRD100-RR-TKT-1001.docx",
    "TKT-1001-shared-code.diff",
    "TKT-1001-alpha-tests.diff",
  ],
};

function pkg(status: ReviewPackageStatus): ReviewPackage {
  return {
    review_id: "rev-1001",
    status,
    jira_ticket_key: "TKT-1001",
    jira_ticket: null,
    selected_platforms: [],
    author_identity: null,
    svn_branch: null,
    svn_evidence: null,
    jenkins_evidence: null,
    diffs: [],
    jenkins_builds: [],
    preselected_build: null,
    review_checklist: null,
    review_record: null,
    missing: [],
  };
}

function respond(status: number, body: unknown): Fetch & { calls: string[] } {
  const calls: string[] = [];
  const fn = async (input: string, init?: RequestInit) => {
    calls.push(`${init?.method} ${input}`);
    return new Response(JSON.stringify(body), { status });
  };
  return Object.assign(fn, { calls });
}

function error(code: string, message = "server message"): ApiError {
  return { code, message, source: null };
}

function shown(code: string, message?: string): string {
  return messageFor(error(code, message), exportMessages("rev-1001"));
}

describe("canExport", () => {
  it("is true only for Materials assembled", () => {
    expect(canExport(pkg("Materials assembled"))).toBe(true);
    expect(canExport(pkg("In preparation"))).toBe(false);
    expect(canExport(pkg("Pending build validation"))).toBe(false);
  });
});

describe("exportArtifacts", () => {
  it("posts to the export resource and returns the success data unchanged", async () => {
    const fetchFn = respond(200, { data: RESULT });

    const result = await exportArtifacts("rev-1001", fetchFn);

    expect(result).toEqual({ ok: true, data: RESULT });
    expect(fetchFn.calls).toEqual([
      "POST /api/v1/review-packages/rev-1001/export",
    ]);
  });

  it("returns the server's error as it came", async () => {
    const body = {
      error: { code: "SVN_COMMIT_FAILED", message: "m", source: "SVN" },
    };

    const result = await exportArtifacts("rev-1001", respond(502, body));

    expect(result).toEqual({ ok: false, error: body.error });
  });

  it("never reports a 200 of another shape as success (4a2)", async () => {
    const result = await exportArtifacts(
      "rev-1001",
      respond(200, { data: { folder: "reviews/TKT-1001" } }),
    );

    expect(result.ok).toBe(false);
    expect(!result.ok && result.error.code).toBe(API_UNREACHABLE);
  });
});

describe("export error messages", () => {
  it("gives each row of the Error messages table", () => {
    expect(shown("REVIEW_PACKAGE_NOT_EXPORTABLE")).toBe(
      "This package can be exported once its materials are assembled.",
    );
    expect(
      shown(
        "EXPORT_TEMPLATE_UNAVAILABLE",
        "The Review Record template is missing.",
      ),
    ).toBe(
      "The Review Record template is missing. Nothing was exported. Ask the maintainer to check the template settings.",
    );
    expect(shown("EXPORT_INCOMPLETE", "The review package has no Diffs.")).toBe(
      "The package cannot be exported yet: The review package has no Diffs.",
    );
    expect(shown("EXPORT_GENERATION_FAILED")).toBe(
      "The review documents could not be generated, so nothing was exported. Try again; if it keeps happening, report the code shown below.",
    );
    expect(shown("SVN_UNAVAILABLE")).toBe(
      "SVN did not respond, so nothing was exported. Try Export again later.",
    );
    expect(shown("SVN_COMMIT_FAILED")).toBe(
      "SVN refused the export, so nothing was exported. Ask the maintainer to check the SVN account's access to the review folder.",
    );
  });

  it("reads REVIEW_PACKAGE_NOT_FOUND and the shared codes as on the review package page", () => {
    expect(shown("REVIEW_PACKAGE_NOT_FOUND")).toBe(
      "There is no review package with the id rev-1001. Check the id and load it again.",
    );
    expect(shown(API_UNREACHABLE)).toBe(
      "RevView/OMNI could not be reached. Check that the application is running.",
    );
  });

  it("reloads the package only after REVIEW_PACKAGE_NOT_EXPORTABLE", () => {
    expect(reloadAfterExportError("REVIEW_PACKAGE_NOT_EXPORTABLE")).toBe(true);
    expect(reloadAfterExportError("SVN_UNAVAILABLE")).toBe(false);
    expect(reloadAfterExportError("EXPORT_INCOMPLETE")).toBe(false);
  });
});
