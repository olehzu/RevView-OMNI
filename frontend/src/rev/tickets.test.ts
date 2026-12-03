import { describe, expect, it } from "vitest";
import type { Fetch } from "../api";
import { getTicket, listTickets, ticketErrorMessage } from "./tickets";

const ticket = {
  key: "TKT-1001",
  title: "Prevent scheduler rollover after a missed timer tick",
  status: "In Progress",
  owner: "Synthetic Owner A",
};

function response(data: unknown): Fetch {
  return () =>
    Promise.resolve(new Response(JSON.stringify({ data }), { status: 200 }));
}

describe("ticket API calls", () => {
  it("lists the Jira Ticket summaries", async () => {
    await expect(listTickets(response([ticket]))).resolves.toEqual({
      ok: true,
      data: [ticket],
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
      listTickets(response([{ ...ticket, owner: null }])),
    ).resolves.toMatchObject({
      ok: false,
      error: { code: "API_UNREACHABLE" },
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
