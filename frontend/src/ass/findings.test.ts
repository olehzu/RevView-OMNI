import { describe, expect, it } from "vitest";
import { API_UNREACHABLE, type ApiError, type Fetch } from "../api";
import { messageFor } from "../errors";
import {
  afterFindingError,
  editFinding,
  editRequest,
  type Finding,
  findingLocation,
  findingMessages,
  findingReferences,
  listFindings,
  mergedDescription,
  mergedLine,
  needsFollowUp,
  needsTraceableEvidence,
  possibleDuplicates,
  recordFinding,
  respondToFinding,
} from "./findings";

// Synthetic Data, shaped like the API contract (design/ass.md).
const A = "code/alpha/branches/SYN-1-timer-fix/src/scheduler.c";
const B = "code/alpha/branches/SYN-1-timer-fix/src/scheduler.h";

function finding(changes: Partial<Finding> = {}): Finding {
  return {
    review_id: "rev-0002",
    finding_id: "F-1",
    platform: "alpha",
    reviewer_identity: "Synthetic Reviewer",
    description: "The timer resets twice.",
    checklist_item: "Traces to ticket",
    file_path: A,
    line: "40-48",
    resolution_status: "open",
    author_position: null,
    author_response_text: null,
    version: 1,
    created_at_utc: "2026-12-05T03:00:00Z",
    updated_at_utc: "2026-12-05T03:00:00Z",
    ...changes,
  };
}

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

describe("finding helpers", () => {
  it("trims the references and sends blanks as null", () => {
    expect(findingReferences(" Traces to ticket ", "", "  ")).toEqual({
      checklist_item: "Traces to ticket",
      file_path: null,
      line: null,
    });
  });

  it("prompts for traceable evidence while the file or line is missing (2a1)", () => {
    expect(needsTraceableEvidence(findingReferences("", "", ""))).toBe(true);
    expect(needsTraceableEvidence(findingReferences("", A, ""))).toBe(true);
    expect(needsTraceableEvidence(findingReferences("", A, "42"))).toBe(false);
  });

  it("matches open findings in the section with the same file and item (3a1)", () => {
    const findings = [
      finding(),
      finding({ finding_id: "F-2", checklist_item: "Does what is asked" }),
      finding({ finding_id: "F-3", file_path: B }),
      finding({ finding_id: "F-4", platform: "shared" }),
      finding({ finding_id: "F-5", resolution_status: "concurred" }),
      finding({ finding_id: "F-6", resolution_status: "disputed" }),
      finding({ finding_id: "F-7" }),
    ];
    const refs = findingReferences("traces to TICKET", A, "1");
    expect(
      possibleDuplicates(findings, "alpha", refs).map((f) => f.finding_id),
    ).toEqual(["F-1", "F-7"]);
  });

  it("matches a general finding only against general ones", () => {
    const general = finding({
      checklist_item: null,
      file_path: null,
      line: null,
    });
    const refs = findingReferences("", "", "");
    expect(possibleDuplicates([general, finding()], "alpha", refs)).toEqual([
      general,
    ]);
  });

  it("merges the new wording after the existing for the Reviewer to edit (3a2)", () => {
    expect(mergedDescription("Resets twice.", " Also leaks. ")).toBe(
      "Resets twice.\n\nAlso leaks.",
    );
    expect(mergedDescription("Resets twice.", "  ")).toBe("Resets twice.");
    expect(mergedDescription("Resets twice.", " Resets twice. ")).toBe(
      "Resets twice.",
    );
    expect(
      mergedDescription("Resets twice.\n\nAlso leaks.", "Also leaks."),
    ).toBe("Resets twice.\n\nAlso leaks.");
  });

  it("keeps new wording that only appears inside the existing text (3a2)", () => {
    expect(mergedDescription("Timer leaks memory on reset.", "leaks")).toBe(
      "Timer leaks memory on reset.\n\nleaks",
    );
  });

  it("keeps the new line when merging (3a2)", () => {
    expect(mergedLine("40-48", " 120 ")).toBe("40-48, 120");
    expect(mergedLine("40-48", "")).toBe("40-48");
    expect(mergedLine("40-48, 120", "120")).toBe("40-48, 120");
    expect(mergedLine(null, "120")).toBe("120");
    expect(mergedLine(null, "")).toBe("");
  });

  it("sends only the changed fields in an edit, so an unchanged item is left out", () => {
    const stored = finding({ version: 3 });
    expect(
      editRequest(
        stored,
        "Reworded.",
        findingReferences("Traces to ticket", A, "40-48"),
      ),
    ).toEqual({ version: 3, description: "Reworded." });
    expect(
      editRequest(
        stored,
        ` ${stored.description} `,
        findingReferences("", B, ""),
      ),
    ).toEqual({ version: 3, checklist_item: null, file_path: B, line: null });
  });

  it("shows where a finding points", () => {
    expect(findingLocation(finding())).toBe("scheduler.c:40-48");
    expect(findingLocation(finding({ line: null }))).toBe("scheduler.c");
    expect(findingLocation(finding({ file_path: null, line: null }))).toBe(
      "no file",
    );
  });

  it("counts open and disputed findings as needing follow-up (5a2)", () => {
    expect(needsFollowUp(finding())).toBe(true);
    expect(needsFollowUp(finding({ resolution_status: "disputed" }))).toBe(
      true,
    );
    expect(needsFollowUp(finding({ resolution_status: "concurred" }))).toBe(
      false,
    );
  });
});

describe("finding error messages", () => {
  const messages = findingMessages("rev-0002");

  it("gives each Error messages row", () => {
    expect(
      messageFor(
        error("FINDING_INVALID", "A line needs the file it is in."),
        messages,
      ),
    ).toBe("The finding could not be saved: A line needs the file it is in.");
    expect(messageFor(error("FINDING_INVALID"), messages)).toBe(
      "The finding could not be saved.",
    );
    expect(
      messageFor(
        error(
          "FINDING_POSSIBLE_DUPLICATE",
          "F-1 is open in the alpha section with the same file and Checklist Item",
        ),
        messages,
      ),
    ).toBe(
      "This looks like an existing finding: F-1 is open in the alpha section with the same file and Checklist Item. Edit that finding, or save this one as a separate finding.",
    );
    expect(messageFor(error("FINDING_NOT_OPEN"), messages)).toBe(
      "The Author has already responded to this finding, so it can no longer be edited. Record a new finding instead.",
    );
    expect(messageFor(error("FINDING_STALE"), messages)).toBe(
      "This finding was changed elsewhere since you opened it. Reload it, then make your changes again.",
    );
    expect(messageFor(error("FINDING_NOT_FOUND"), messages)).toBe(
      "That finding no longer exists in this review.",
    );
  });

  it("keeps the assessment rows the finding form can meet", () => {
    expect(messageFor(error("REVIEW_NOT_OPEN_FOR_ASSESSMENT"), messages)).toBe(
      "This review is not open for assessment. It can be assessed once its Reviewers have been notified.",
    );
    expect(
      messageFor(error("REVIEW_TEMPLATE_UNAVAILABLE"), messages),
    ).toContain("Review Checklist template could not be read");
  });

  it("says what the page does after each code", () => {
    expect(afterFindingError("REVIEW_NOT_OPEN_FOR_ASSESSMENT")).toBe(
      "reload-sections",
    );
    expect(afterFindingError("REVIEW_SECTION_NOT_FOUND")).toBe(
      "back-to-sections",
    );
    expect(afterFindingError("FINDING_POSSIBLE_DUPLICATE")).toBe(
      "show-duplicates",
    );
    expect(afterFindingError("FINDING_NOT_OPEN")).toBe("reload-findings");
    expect(afterFindingError("FINDING_NOT_FOUND")).toBe("reload-findings");
    expect(afterFindingError("FINDING_STALE")).toBe("offer-reload");
    expect(afterFindingError("FINDING_INVALID")).toBe("keep-form");
  });
});

describe("finding API calls", () => {
  it("lists a section's findings", async () => {
    const calls: { input: unknown }[] = [];
    const result = await listFindings(
      "rev 2",
      "alpha",
      replying(200, { data: { findings: [finding()] } }, calls),
    );
    expect(result).toEqual({ ok: true, data: [finding()] });
    expect(String(calls[0].input)).toContain(
      "/review-packages/rev%202/findings?platform=alpha",
    );
  });

  it("records, edits, and answers with the contract's methods and bodies", async () => {
    const calls: { input: unknown; init?: RequestInit }[] = [];
    const reply = replying(201, { data: finding() }, calls);
    await recordFinding(
      "rev-0002",
      {
        platform: "alpha",
        description: "x",
        ...findingReferences("", "", ""),
        confirm_new: true,
      },
      reply,
    );
    await editFinding(
      "rev-0002",
      "F-1",
      { description: "y", ...findingReferences("", A, ""), version: 1 },
      reply,
    );
    await respondToFinding(
      "rev-0002",
      "F-1",
      { position: "dispute", text: "z", version: 2 },
      reply,
    );
    expect(calls.map((c) => c.init?.method)).toEqual(["POST", "PATCH", "PUT"]);
    expect(String(calls[0].input)).toMatch(
      /\/review-packages\/rev-0002\/findings$/,
    );
    expect(String(calls[1].input)).toMatch(/\/findings\/F-1$/);
    expect(String(calls[2].input)).toMatch(/\/findings\/F-1\/author-response$/);
    expect(JSON.parse(String(calls[0].init?.body))).toEqual({
      platform: "alpha",
      description: "x",
      checklist_item: null,
      file_path: null,
      line: null,
      confirm_new: true,
    });
    expect(JSON.parse(String(calls[2].init?.body))).toEqual({
      position: "dispute",
      text: "z",
      version: 2,
    });
  });

  it("passes an error through with its code", async () => {
    const result = await recordFinding(
      "rev-0002",
      {
        platform: "alpha",
        description: "x",
        ...findingReferences("", "", ""),
        confirm_new: false,
      },
      replying(409, {
        error: {
          code: "FINDING_POSSIBLE_DUPLICATE",
          message: "F-1 is open",
          source: null,
        },
      }),
    );
    expect(result).toEqual({
      ok: false,
      error: error("FINDING_POSSIBLE_DUPLICATE", "F-1 is open"),
    });
  });

  it("never shows a 2xx body of another shape as success", async () => {
    const result = await respondToFinding(
      "rev-0002",
      "F-1",
      { position: "concur", text: "ok", version: 1 },
      replying(200, { data: { finding_id: "F-1" } }),
    );
    expect(result.ok).toBe(false);
    expect(!result.ok && result.error.code).toBe(API_UNREACHABLE);
  });
});
