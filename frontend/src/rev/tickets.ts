import {
  API_UNREACHABLE,
  type ApiError,
  type ApiResult,
  type Fetch,
  request,
} from "../api";
import { messageFor, type AreaMessages } from "../errors";
import { PLATFORM_ORDER, type Platform } from "./reviewPackage";

export interface JiraTicketSummary {
  key: string;
  title: string;
  status: string;
  owner: string;
}

export interface JiraTicket extends JiraTicketSummary {
  assignee: string;
  priority: string;
  platforms: Platform[];
  updated_at: string;
  description: string | null;
}

const TICKET_MESSAGES: AreaMessages = {
  JIRA_UNAVAILABLE: () =>
    "Jira did not respond, so ticket information could not be verified. Try again later.",
  JIRA_TICKET_NOT_FOUND: () =>
    "That Jira Ticket could not be found. Select another ticket from the dashboard.",
};

export function ticketErrorMessage(error: ApiError): string {
  return messageFor(error, TICKET_MESSAGES);
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isTicketSummary(value: unknown): value is JiraTicketSummary {
  return (
    isObject(value) &&
    typeof value.key === "string" &&
    typeof value.title === "string" &&
    typeof value.status === "string" &&
    typeof value.owner === "string"
  );
}

function isTicket(value: unknown): value is JiraTicket {
  return (
    isObject(value) &&
    isTicketSummary(value) &&
    typeof value.assignee === "string" &&
    typeof value.priority === "string" &&
    Array.isArray(value.platforms) &&
    value.platforms.every((platform) =>
      (PLATFORM_ORDER as readonly unknown[]).includes(platform),
    ) &&
    typeof value.updated_at === "string" &&
    (typeof value.description === "string" || value.description === null)
  );
}

function unreachable(): ApiResult<never> {
  return {
    ok: false,
    error: {
      code: API_UNREACHABLE,
      message: "The Jira Ticket response was not valid.",
      source: null,
    },
  };
}

async function ticketResult(
  pending: Promise<ApiResult<unknown>>,
): Promise<ApiResult<JiraTicket>> {
  const result = await pending;
  if (!result.ok) {
    return result;
  }
  return isTicket(result.data)
    ? { ok: true, data: result.data }
    : unreachable();
}

export async function listTickets(
  fetchFn?: Fetch,
): Promise<ApiResult<JiraTicketSummary[]>> {
  const result = await request<unknown>("GET", "/jira-tickets", fetchFn);
  if (!result.ok) {
    return result;
  }
  if (Array.isArray(result.data) && result.data.every(isTicketSummary)) {
    return { ok: true, data: result.data };
  }
  return unreachable();
}

export function getTicket(
  ticketKey: string,
  fetchFn?: Fetch,
): Promise<ApiResult<JiraTicket>> {
  return ticketResult(
    request<unknown>(
      "GET",
      `/jira-tickets/${encodeURIComponent(ticketKey)}`,
      fetchFn,
    ),
  );
}

export function filterTickets(
  tickets: readonly JiraTicketSummary[],
  owner: string | null,
  status: string | null,
): JiraTicketSummary[] {
  return tickets.filter(
    (ticket) =>
      (owner === null || ticket.owner === owner) &&
      (status === null || ticket.status === status),
  );
}

export function formatTicketTime(value: string): string {
  if (!/(?:Z|[+-]\d{2}:?\d{2})$/i.test(value.trim())) {
    return value;
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat("en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZone: "America/Chicago",
    timeZoneName: "short",
  }).format(date);
}
