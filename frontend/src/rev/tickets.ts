import {
  API_UNREACHABLE,
  type ApiError,
  type ApiResult,
  type Fetch,
  request,
} from "../api";
import { messageFor, type AreaMessages } from "../errors";

export interface JiraTicket {
  key: string;
  title: string;
  status: string;
  owner: string;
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

function isTicket(value: unknown): value is JiraTicket {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value) &&
    "key" in value &&
    typeof value.key === "string" &&
    "title" in value &&
    typeof value.title === "string" &&
    "status" in value &&
    typeof value.status === "string" &&
    "owner" in value &&
    typeof value.owner === "string"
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
): Promise<ApiResult<JiraTicket[]>> {
  const result = await request<unknown>("GET", "/jira-tickets", fetchFn);
  if (!result.ok) {
    return result;
  }
  if (Array.isArray(result.data) && result.data.every(isTicket)) {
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
