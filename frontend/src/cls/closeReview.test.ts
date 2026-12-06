import { describe, expect, it } from "vitest";
import { API_UNREACHABLE, type ApiError, type Fetch } from "../api";
import type { ReviewSections } from "../ass/assessment";
import type { Finding } from "../ass/findings";
import { messageFor } from "../errors";
import type { ReviewPackage, ReviewPackageStatus } from "../rev/reviewPackage";
import {
  afterClosureError,
  blockingSections,
  canClose,
  type ClosureRecord,
  closeReview,
  closureMessages,
  dispositionRequired,
  finalStatusOptions,
  getClosure,
  listAllFindings,
  seenFrom,
  showsClosure,
} from "./closeReview";

// Synthetic Data, shaped like the API contract's example (design/cls.md).
const RECORD: ClosureRecord = {
  review_id: "rev-6f1c",
  status: "Closed",
  final_status: "closed-with-findings",
  disposition: "F-2 accepted for the next release under TKT-1044.",
  findings_summary: {
    counts: { open: 0, concurred: 1, disputed: 1 },
    findings: [
      {
        finding_id: "F-1",
        platform: "shared",
        resolution_status: "concurred",
        author_position: "concur",
      },
      {
        finding_id: "F-2",
        platform: "alpha",
        resolution_status: "disputed",
        author_position: "dispute",
      },
    ],
  },
  closed_by: "Synthetic Author",
  requested_at_utc: "2027-02-10T16:02:11Z",
  closed_at_utc: "2027-02-10T16:02:13Z",
  folder: "reviews/TKT-1001",
  folder_link: "https://svn.example.invalid/repo/reviews/TKT-1001",
  revision: "2107",
  files: ["TKT-1001 Review Checklist.xlsx", "SYNCO-PRD100-RR-TKT-1001.docx"],
};

function pkg(status: ReviewPackageStatus): ReviewPackage {
  return {
    review_id: "rev-6f1c",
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

function finding(
  id: string,
  status: Finding["resolution_status"],
  version = 1,
): Finding {
  return {
    review_id: "rev-6f1c",
    finding_id: id,
    platform: "alpha",
    reviewer_identity: "Synthetic Reviewer",
    description: "Synthetic.",
    checklist_item: null,
    file_path: null,
    line: null,
    resolution_status: status,
    author_position: null,
    author_response_text: null,
    version,
    created_at_utc: "2027-02-10T16:00:00Z",
    updated_at_utc: "2027-02-10T16:00:00Z",
  };
}

const SECTIONS: ReviewSections = {
  needs_follow_up: false,
  sections: [
    {
      platform: "shared",
      assessments: [
        {
          reviewer_identity: "Synthetic Reviewer",
          state: "pass",
          answered: 10,
          total: 10,
        },
      ],
    },
    {
      platform: "alpha",
      assessments: [
        {
          reviewer_identity: "Synthetic Reviewer",
          state: "in progress",
          answered: 4,
          total: 30,
        },
      ],
    },
    { platform: "beta", assessments: [] },
  ],
};

function respond(status: number, body: unknown) {
  const calls: { method?: string; url: string; body?: unknown }[] = [];
  const fn: Fetch = async (input, init) => {
    calls.push({
      method: init?.method,
      url: input,
      body:
        init?.body === undefined ? undefined : JSON.parse(String(init.body)),
    });
    return new Response(JSON.stringify(body), { status });
  };
  return Object.assign(fn, { calls });
}

function error(code: string, message = "server message"): ApiError {
  return { code, message, source: null };
}

function shown(code: string, frozen: boolean, message?: string): string {
  return messageFor(error(code, message), closureMessages("rev-6f1c", frozen));
}

describe("canClose and showsClosure", () => {
  it("offers closing only for Notified and Closure pending", () => {
    expect(canClose(pkg("Notified"))).toBe(true);
    expect(canClose(pkg("Closure pending"))).toBe(true);
    expect(canClose(pkg("Closed"))).toBe(false);
    expect(canClose(pkg("Materials assembled"))).toBe(false);
  });

  it("shows the panel from Notified on, and never before", () => {
    expect(showsClosure(pkg("Closed"))).toBe(true);
    expect(showsClosure(pkg("Notified"))).toBe(true);
    expect(showsClosure(pkg("Materials assembled"))).toBe(false);
    expect(showsClosure(pkg("In preparation"))).toBe(false);
  });
});

describe("the form's 3a rules (OI-71, OI-69)", () => {
  it("requires a disposition and withholds pass while a finding is open or disputed", () => {
    for (const status of ["open", "disputed"] as const) {
      const findings = [finding("F-1", "concurred"), finding("F-2", status)];
      expect(dispositionRequired(findings)).toBe(true);
      expect(finalStatusOptions(findings)).toEqual([
        "fail",
        "closed-with-findings",
      ]);
    }
  });

  it("treats concurred as addressed", () => {
    const findings = [finding("F-1", "concurred")];
    expect(dispositionRequired(findings)).toBe(false);
    expect(finalStatusOptions(findings)).toEqual([
      "pass",
      "fail",
      "closed-with-findings",
    ]);
    expect(dispositionRequired([])).toBe(false);
  });
});

describe("blockingSections and seenFrom", () => {
  it("names each section that would block closure (2a)", () => {
    const several: ReviewSections = {
      needs_follow_up: false,
      sections: [
        {
          platform: "alpha",
          assessments: [
            { reviewer_identity: "A", state: "pass", answered: 1, total: 1 },
            { reviewer_identity: "B", state: "pass", answered: 1, total: 1 },
          ],
        },
      ],
    };

    expect(blockingSections(SECTIONS)).toEqual([
      "alpha: in progress",
      "beta: unassessed",
    ]);
    expect(blockingSections(several)).toEqual([
      "alpha: assessed by several Reviewers",
    ]);
  });

  it("sends what the page shows: each finding's version, each assessment's state", () => {
    expect(seenFrom(SECTIONS, [finding("F-1", "open", 3)])).toEqual({
      findings: [{ finding_id: "F-1", version: 3 }],
      sections: [
        {
          platform: "shared",
          reviewer_identity: "Synthetic Reviewer",
          state: "pass",
        },
        {
          platform: "alpha",
          reviewer_identity: "Synthetic Reviewer",
          state: "in progress",
        },
      ],
    });
  });
});

describe("the closure calls", () => {
  it("posts the request and returns the record unchanged", async () => {
    const fetchFn = respond(200, { data: RECORD });
    const body = {
      final_status: "closed-with-findings" as const,
      disposition: "Accepted.",
      seen: { findings: [], sections: [] },
    };

    const result = await closeReview("rev-6f1c", body, fetchFn);

    expect(result).toEqual({ ok: true, data: RECORD });
    expect(fetchFn.calls).toEqual([
      {
        method: "POST",
        url: "/api/v1/review-packages/rev-6f1c/closure",
        body,
      },
    ]);
  });

  it("retries with no body", async () => {
    const fetchFn = respond(200, { data: RECORD });

    await closeReview("rev-6f1c", undefined, fetchFn);

    expect(fetchFn.calls[0].body).toBeUndefined();
  });

  it("reads the record, and every finding of the review", async () => {
    const pending = { ...RECORD, status: "Closure pending", revision: null };
    const getFetch = respond(200, { data: pending });
    const listFetch = respond(200, {
      data: { findings: [finding("F-1", "open")] },
    });

    expect(await getClosure("rev-6f1c", getFetch)).toEqual({
      ok: true,
      data: pending,
    });
    expect((await listAllFindings("rev-6f1c", listFetch)).ok).toBe(true);
    expect(getFetch.calls[0].url).toBe(
      "/api/v1/review-packages/rev-6f1c/closure",
    );
    expect(listFetch.calls[0].url).toBe(
      "/api/v1/review-packages/rev-6f1c/findings",
    );
  });

  it("returns the server's error as it came, and never a 200 of another shape", async () => {
    const body = {
      error: { code: "SVN_UNAVAILABLE", message: "m", source: "SVN" },
    };

    expect(await closeReview("r", undefined, respond(503, body))).toEqual({
      ok: false,
      error: body.error,
    });
    const odd = await closeReview(
      "r",
      undefined,
      respond(200, { data: { status: "Closed" } }),
    );
    expect(!odd.ok && odd.error.code).toBe(API_UNREACHABLE);
  });
});

describe("closure error messages (design/cls.md, Closure panel)", () => {
  it("gives each row of the table", () => {
    expect(
      shown("REVIEW_NOT_CLOSABLE", false, 'The review package is "Closed".'),
    ).toBe(
      'The review package is "Closed". Only a review whose Reviewers have been notified can be closed.',
    );
    expect(
      shown("CLOSURE_SECTIONS_INCOMPLETE", false, "alpha: in progress"),
    ).toBe(
      "The review cannot be closed yet. These sections are not resolved: alpha: in progress.",
    );
    expect(
      shown(
        "CLOSURE_INVALID",
        false,
        "A disposition is required while F-2 is unresolved.",
      ),
    ).toBe(
      "The review could not be closed: A disposition is required while F-2 is unresolved.",
    );
    expect(shown("CLOSURE_STALE", false)).toBe(
      "The findings or section results changed since you opened this page. Check them, then close again.",
    );
    expect(shown("CLOSURE_OUTCOME_FIXED", true)).toBe(
      "This review's outcome was already recorded and cannot be changed. Retry closing to finish it.",
    );
    expect(shown("CLOSURE_NOT_FOUND", false)).toBe(
      "This review has not been closed.",
    );
  });

  it("says the outcome is saved only when the review is Closure pending", () => {
    for (const code of [
      "SVN_UNAVAILABLE",
      "SVN_COMMIT_FAILED",
      "EXPORT_TEMPLATE_UNAVAILABLE",
      "REVIEW_TEMPLATE_UNAVAILABLE",
      "EXPORT_INCOMPLETE",
      "EXPORT_GENERATION_FAILED",
    ]) {
      expect(shown(code, true, "SVN is unavailable.")).toBe(
        "The outcome is saved, but the evidence could not be retained, so the review is Closure pending: SVN is unavailable. Retry closing later; if it keeps failing, ask the maintainer to check the templates and the SVN account's access.",
      );
      expect(shown(code, false, "The review package has no Diffs.")).toBe(
        "The review was not closed, and nothing was saved: The review package has no Diffs.",
      );
      expect(afterClosureError(code)).toBe("check-pending");
    }
  });

  it("says what the page does next", () => {
    expect(afterClosureError("REVIEW_NOT_CLOSABLE")).toBe("reload-package");
    expect(afterClosureError("CLOSURE_SECTIONS_INCOMPLETE")).toBe(
      "reload-sections",
    );
    expect(afterClosureError("CLOSURE_STALE")).toBe(
      "reload-sections-and-findings",
    );
    expect(afterClosureError("CLOSURE_OUTCOME_FIXED")).toBe("reload-closure");
    expect(afterClosureError("CLOSURE_INVALID")).toBe("nothing");
  });
});
