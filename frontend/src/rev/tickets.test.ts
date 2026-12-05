import { describe, expect, it } from "vitest";
import type { Fetch } from "../api";
import {
  filterTickets,
  formatTicketTime,
  getTicket,
  listTickets,
  ticketErrorMessage,
  type JiraTicket,
  type JiraTicketSummary,
} from "./tickets";

const summary: JiraTicketSummary = {
  key: "TKT-1001",
  title: "Prevent scheduler rollover after a missed timer tick",
  status: "In Progress",
  owner: "Synthetic Owner A",
};

const ticket: JiraTicket = {
  ...summary,
  assignee: "Synthetic Assignee A",
  priority: "High",
  platforms: ["shared", "alpha"],
  updated_at: "2026-12-01T16:20:00Z",
  description: "Synthetic ticket description.",
};

function response(data: unknown): Fetch {
  return () =>
    Promise.resolve(new Response(JSON.stringify({ data }), { status: 200 }));
}

describe("ticket API calls", () => {
  it("lists the Jira Ticket summaries", async () => {
    await expect(listTickets(response([summary]))).resolves.toEqual({
      ok: true,
      data: [summary],
    });
  });

  it("retrieves a selected ticket with an encoded key", async () => {
    const calls: string[] = [];
    const fetchFn: Fetch = (url) => {
      calls.push(url);
      return Promise.resolve(
        new Response(JSON.stringify({ data: ticket }), { status: 200 }),
      );
    };

    await expect(getTicket("TKT/1001", fetchFn)).resolves.toMatchObject({
      ok: true,
      data: ticket,
    });
    expect(calls).toEqual(["/api/v1/jira-tickets/TKT%2F1001"]);
  });

  it("rejects malformed ticket data instead of showing an empty success", async () => {
    await expect(
      listTickets(response([{ ...summary, owner: null }])),
    ).resolves.toMatchObject({
      ok: false,
      error: { code: "API_UNREACHABLE" },
    });
  });

  describe("ticket filtering", () => {
    const tickets: JiraTicketSummary[] = [
      summary,
      {
        ...summary,
        key: "TKT-1002",
        status: "Open",
        owner: "Synthetic Owner B",
      },
    ];

    it("applies Owner and Status filters together", () => {
      expect(
        filterTickets(tickets, "Synthetic Owner A", "In Progress"),
      ).toEqual([summary]);
      expect(filterTickets(tickets, "Synthetic Owner A", "Open")).toEqual([]);
    });

    it("leaves a dimension unfiltered when it is null", () => {
      expect(filterTickets(tickets, null, "Open")).toEqual([tickets[1]]);
      expect(filterTickets(tickets, "Synthetic Owner A", null)).toEqual([
        summary,
      ]);
    });
  });

  describe("formatTicketTime", () => {
    it("displays an offset timestamp in Central Time", () => {
      expect(formatTicketTime("2026-12-01T16:20:00Z")).toContain(
        "10:20 AM CST",
      );
    });

    it("does not label a timestamp with no zone", () => {
      expect(formatTicketTime("2026-12-01T16:20:00")).toBe(
        "2026-12-01T16:20:00",
      );
    });
  });

  it("uses explicit messages for Jira outages and missing tickets", () => {
    expect(
      ticketErrorMessage({
        code: "JIRA_UNAVAILABLE",
        message: "private adapter detail",
        source: "Jira",
      }),
    ).toContain("Try again later.");
    expect(
      ticketErrorMessage({
        code: "JIRA_TICKET_NOT_FOUND",
        message: "private adapter detail",
        source: null,
      }),
    ).toContain("Select another ticket");
  });
});
