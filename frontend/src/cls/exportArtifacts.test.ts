import { afterEach, describe, expect, it, vi } from "vitest";
import { API_UNREACHABLE, type ApiError, type Fetch } from "../api";
import { messageFor } from "../errors";
import { getSession, setSession } from "../auth/session";
import type { ReviewPackage, ReviewPackageStatus } from "../rev/reviewPackage";
import {
  canExport,
  closedDownloadMessage,
  downloadFile,
  downloadMessage,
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

describe("downloadFile (step 5)", () => {
  afterEach(() => {
    setSession(null);
    vi.unstubAllGlobals();
  });
  const NAME = "TKT-1001 Review Checklist.xlsx";

  it("authenticates the real download path and preserves the file bytes", async () => {
    setSession({ access_token: "synthetic-token", user_id: "demo" });
    const bytes = new Uint8Array([0, 255, 128, 65]);
    const fetchMock = vi.fn(
      async (_input: RequestInfo | URL, _init?: RequestInit) =>
        new Response(bytes),
    );
    vi.stubGlobal("fetch", fetchMock);
    const result = await downloadFile("rev-1001", NAME, "2041");
    expect(
      new Headers(fetchMock.mock.calls[0]?.[1]?.headers).get("Authorization"),
    ).toBe("Bearer synthetic-token");
    expect(result.ok).toBe(true);
    if (result.ok)
      expect(new Uint8Array(await result.data.arrayBuffer())).toEqual(bytes);
  });

  it("clears an expired session when the real download path returns 401", async () => {
    setSession({ access_token: "expired", user_id: "demo" });
    vi.stubGlobal(
      "fetch",
      vi.fn(
        async () =>
          new Response(
            JSON.stringify({
              error: {
                code: "AUTH_REJECTED",
                message: "Sign in",
                source: null,
              },
            }),
            { status: 401 },
          ),
      ),
    );
    const result = await downloadFile("rev-1001", NAME, "2041");
    expect(result.ok).toBe(false);
    expect(getSession()).toBeNull();
  });

  function file(status: number, body: BodyInit): Fetch & { calls: string[] } {
    const calls: string[] = [];
    const fn = async (input: string, init?: RequestInit) => {
      calls.push(`${init?.method} ${input}`);
      return new Response(body, { status });
    };
    return Object.assign(fn, { calls });
  }

  it("requests the file with its name encoded and returns the Blob", async () => {
    const bytes = new Uint8Array([0x50, 0x4b, 0x03, 0x04, 0xff]);
    const fetchFn = file(200, bytes);

    const result = await downloadFile("rev-1001", NAME, "2041", fetchFn);

    expect(fetchFn.calls).toEqual([
      "GET /api/v1/review-packages/rev-1001/export/files/TKT-1001%20Review%20Checklist.xlsx?revision=2041",
    ]);
    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(new Uint8Array(await result.data.arrayBuffer())).toEqual(bytes);
    }
  });

  it.each([
    [404, "EXPORT_FILE_NOT_FOUND", null],
    [503, "SVN_UNAVAILABLE", "SVN"],
  ])("returns the envelope's error on %i", async (status, code, source) => {
    const fetchFn = respond(status, {
      error: { code, message: "m", source },
    });

    const result = await downloadFile("rev-1001", NAME, "2041", fetchFn);

    expect(result).toEqual({
      ok: false,
      error: { code, message: "m", source },
    });
  });

  it("gives API_UNREACHABLE on a rejected fetch or a non-envelope error", async () => {
    const rejected: Fetch = async () => {
      throw new TypeError("offline");
    };
    const notJson = file(502, "<html>bad gateway</html>");

    for (const fetchFn of [rejected, notJson]) {
      const result = await downloadFile("rev-1001", NAME, "2041", fetchFn);
      expect(result.ok ? null : result.error.code).toBe(API_UNREACHABLE);
    }
  });
});

describe("closedDownloadMessage", () => {
  it("offers no Export for a missing file, since a closed review cannot export", () => {
    const shown = (code: string) =>
      messageFor(error(code), closedDownloadMessage("rev-1001"));
    expect(shown("EXPORT_FILE_NOT_FOUND")).toBe(
      "That file is not in SVN at this closure's Revision, so it could not be opened.",
    );
    expect(shown("SVN_UNAVAILABLE")).toBe(
      "SVN did not respond, so the file could not be opened. Try again later.",
    );
  });
});

describe("downloadMessage", () => {
  function downloadShown(code: string): string {
    return messageFor(error(code), downloadMessage("rev-1001"));
  }

  it("gives the two download rows", () => {
    expect(downloadShown("EXPORT_FILE_NOT_FOUND")).toBe(
      "That file is not in SVN at this export's Revision. Export again, then open the file.",
    );
    expect(downloadShown("SVN_UNAVAILABLE")).toBe(
      "SVN did not respond, so the file could not be opened. Try again later.",
    );
  });

  it("gives the export's message for every other code", () => {
    for (const code of [
      "REVIEW_PACKAGE_NOT_FOUND",
      "VALIDATION_FAILED",
      "INTERNAL_ERROR",
      API_UNREACHABLE,
      "SOMETHING_NEW",
    ]) {
      expect(downloadShown(code)).toBe(shown(code, "server message"));
    }
  });
});
