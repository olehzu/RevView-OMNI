import { describe, expect, it } from "vitest";
import { API_UNREACHABLE, type ApiError, type Fetch } from "../api";
import { messageFor } from "../errors";
import {
  afterAssessmentError,
  assessmentMessages,
  assessmentRequest,
  canSave,
  getReviewSection,
  gridFrom,
  gridGaps,
  isResolved,
  listReviewSections,
  progressLabel,
  reviewDate,
  type SavedAssessment,
  type SaveResult,
  saveAssessment,
} from "./assessment";

// Synthetic Data, shaped like the API contract (design/ass.md).
const A = "code/alpha/branches/SYN-1-timer-fix/src/scheduler.c";
const B = "code/alpha/branches/SYN-1-timer-fix/src/scheduler.h";
const ITEMS = ["Traces to ticket", "Does what is asked"];

const SAVED: SavedAssessment = {
  platform: "alpha",
  reviewer_identity: "Synthetic Reviewer",
  result: "pass",
  reason: null,
  files: [
    {
      path: A,
      answers: { "Traces to ticket": "Y", Removed: "N" },
      comment: null,
    },
  ],
  version: 1,
  updated_at_utc: "2026-12-05T03:00:00Z",
  state: "in progress",
};

function error(code: string, message = ""): ApiError {
  return { code, message, source: null };
}

function replying(status: number, body: unknown, calls: unknown[] = []): Fetch {
  return (input, init) => {
    calls.push({ input, init });
    return Promise.resolve(
      new Response(JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
      }),
    );
  };
}

describe("grid helpers", () => {
  it("lists the unanswered file x item pairs in file then item order", () => {
    expect(
      gridGaps([A, B], ITEMS, { [A]: { "Traces to ticket": "N/A" } }),
    ).toEqual([
      { path: A, checklist_item: "Does what is asked" },
      { path: B, checklist_item: "Traces to ticket" },
      { path: B, checklist_item: "Does what is asked" },
    ]);
    expect(
      gridGaps([A], ITEMS, {
        [A]: { "Traces to ticket": "Y", "Does what is asked": "N" },
      }),
    ).toEqual([]);
  });

  it("reads a saved grid keeping only the current Checklist Items", () => {
    expect(gridFrom(SAVED, ITEMS)).toEqual({
      [A]: { "Traces to ticket": "Y" },
    });
    expect(gridFrom(null, ITEMS)).toEqual({});
  });

  it("builds the request with every file, trimmed text, and the version", () => {
    expect(
      assessmentRequest(
        [A, B],
        { [A]: { "Traces to ticket": "Y" } },
        { [A]: "  ok  ", [B]: "   " },
        "deferred",
        "  waiting ",
        3,
      ),
    ).toEqual({
      files: [
        { path: A, answers: { "Traces to ticket": "Y" }, comment: "ok" },
        { path: B, answers: {}, comment: null },
      ],
      result: "deferred",
      reason: "waiting",
      version: 3,
    });
  });

  it("labels progress as answered/total and the state", () => {
    expect(
      progressLabel({ state: "in progress", answered: 28, total: 30 }),
    ).toBe("28/30 in progress");
    expect(progressLabel({ state: "pass", answered: 30, total: 30 })).toBe(
      "30/30 pass",
    );
  });

  it("counts only pass, fail, and needs follow-up as resolved", () => {
    expect(
      ["pass", "fail", "needs follow-up"].every((s) => isResolved(s as never)),
    ).toBe(true);
    expect(
      ["unassessed", "in progress", "deferred"].some((s) =>
        isResolved(s as never),
      ),
    ).toBe(false);
  });

  it("offers saving only while the package is Notified", () => {
    expect(canSave("Notified")).toBe(true);
    expect(canSave("Materials assembled")).toBe(false);
  });

  it("shows the Review Date as the Central Time date, so 03:00 UTC is the day before", () => {
    expect(reviewDate("2026-12-05T03:00:00Z")).toBe("2026-12-04");
    expect(reviewDate("2026-12-05T18:00:00Z")).toBe("2026-12-05");
    expect(reviewDate("2026-12-05T03:00:00")).toBe("2026-12-05T03:00:00");
  });
});

describe("Error messages", () => {
  const messages = assessmentMessages("rev-0002");
  const show = (e: ApiError) => messageFor(e, messages);

  it("gives each row of the table", () => {
    expect(show(error("REVIEW_NOT_OPEN_FOR_ASSESSMENT", "server text"))).toBe(
      "This review is not open for assessment. It can be assessed once its Reviewers have been notified.",
    );
    expect(show(error("REVIEW_SECTION_NOT_FOUND"))).toBe(
      "This review has no Review Section for that Platform.",
    );
    expect(show(error("REVIEW_TEMPLATE_UNAVAILABLE", "path"))).toBe(
      "The Review Checklist template could not be read, so the checklist items cannot be shown. Ask the maintainer to check the template settings.",
    );
    expect(show(error("ASSESSMENT_STALE"))).toBe(
      "This assessment was changed elsewhere since you opened it. Reload it, then make your changes again.",
    );
  });

  it("includes the server's message where the table shows it", () => {
    expect(
      show(error("ASSESSMENT_INVALID", "A deferred section needs a reason.")),
    ).toBe(
      "The assessment could not be saved: A deferred section needs a reason.",
    );
    expect(show(error("ASSESSMENT_INVALID", "  "))).toBe(
      "The assessment could not be saved.",
    );
  });

  it("reads REVIEW_PACKAGE_NOT_FOUND and the shared codes as on the review package page", () => {
    expect(show(error("REVIEW_PACKAGE_NOT_FOUND"))).toContain("rev-0002");
    expect(show(error(API_UNREACHABLE))).toContain("could not be reached");
  });

  it("says what the page does next", () => {
    expect(afterAssessmentError("REVIEW_NOT_OPEN_FOR_ASSESSMENT")).toBe(
      "reload-sections",
    );
    expect(afterAssessmentError("REVIEW_SECTION_NOT_FOUND")).toBe(
      "back-to-sections",
    );
    expect(afterAssessmentError("ASSESSMENT_STALE")).toBe("offer-reload");
    expect(afterAssessmentError("ASSESSMENT_INVALID")).toBe("keep-form");
    expect(afterAssessmentError("REVIEW_TEMPLATE_UNAVAILABLE")).toBe(
      "keep-form",
    );
  });
});

describe("API calls", () => {
  it("lists the sections at the review's resource", async () => {
    const calls: { input: string }[] = [];
    const data = {
      sections: [
        {
          platform: "alpha",
          assessments: [
            { reviewer_identity: "R", state: "pass", answered: 30, total: 30 },
          ],
        },
      ],
      needs_follow_up: false,
    };
    const result = await listReviewSections(
      "rev 2",
      replying(200, { data }, calls as unknown[]),
    );
    expect(result).toEqual({ ok: true, data });
    expect(calls[0].input).toBe(
      "/api/v1/review-packages/rev%202/review-sections",
    );
  });

  it("treats a 2xx body of another shape as a failure, never as success", async () => {
    const list = await listReviewSections(
      "rev-0002",
      replying(200, { data: { sections: 3 } }),
    );
    expect(list.ok).toBe(false);
    const view = await getReviewSection(
      "rev-0002",
      "alpha",
      replying(200, { data: {} }),
    );
    expect(!view.ok && view.error.code).toBe(API_UNREACHABLE);
  });

  it("passes an error envelope through", async () => {
    const result = await getReviewSection(
      "rev-0002",
      "alpha",
      replying(503, { error: error("REVIEW_TEMPLATE_UNAVAILABLE", "x") }),
    );
    expect(result).toEqual({
      ok: false,
      error: error("REVIEW_TEMPLATE_UNAVAILABLE", "x"),
    });
  });

  it("saves with PUT to the section's assessment and reads the 5a1 result", async () => {
    const calls: { input: string; init: RequestInit }[] = [];
    const data: SaveResult = {
      assessment: { ...SAVED, result: null },
      progress: { state: "in progress", answered: 1, total: 2 },
      gaps: [{ path: A, checklist_item: "Does what is asked" }],
      result_applied: false,
    };
    const body = assessmentRequest([A], {}, {}, "pass", "", 0);
    const result = await saveAssessment(
      "rev-0002",
      "alpha",
      body,
      replying(200, { data }, calls as unknown[]),
    );
    expect(result).toEqual({ ok: true, data });
    expect(calls[0].input).toBe(
      "/api/v1/review-packages/rev-0002/review-sections/alpha/assessment",
    );
    expect(calls[0].init.method).toBe("PUT");
    expect(JSON.parse(calls[0].init.body as string)).toEqual(body);
  });
});
