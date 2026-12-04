import { API_UNREACHABLE, type ApiResult, type Fetch, request } from "../api";

export type Platform = "shared" | "alpha" | "beta";

export interface JiraTicketSummary {
  key: string;
  title: string;
  status: string;
  owner: string;
  priority: string;
  updated_at: string;
}

export interface JiraTicket extends JiraTicketSummary {
  description: string;
  change_context: string | null;
  assignee: string | null;
  linked_requirements: string[];
  platforms: Platform[];
}

export interface ReviewPackageCreated {
  review_id: string;
  status: "In preparation";
  jira_ticket_key: string;
  jira_snapshot: JiraTicket;
  jira_evidence: "available" | "unavailable";
  jira_entry_mode: "jira" | "manual";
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
    typeof value.owner === "string" &&
    typeof value.priority === "string" &&
    typeof value.updated_at === "string"
  );
}

function isTicket(value: unknown): value is JiraTicket {
  if (!isTicketSummary(value) || !isObject(value)) return false;
  const ticket = value as Record<string, unknown>;
  return (
    typeof ticket.description === "string" &&
    (ticket.change_context === null ||
      typeof ticket.change_context === "string") &&
    (ticket.assignee === null || typeof ticket.assignee === "string") &&
    Array.isArray(ticket.linked_requirements) &&
    ticket.linked_requirements.every(
      (item: unknown) => typeof item === "string",
    ) &&
    Array.isArray(ticket.platforms) &&
    ticket.platforms.every((item: unknown) =>
      ["shared", "alpha", "beta"].includes(item as string),
    )
  );
}

function invalid(message: string): ApiResult<never> {
  return {
    ok: false,
    error: { code: API_UNREACHABLE, message, source: null },
  };
}

export function listJiraTickets(
  filters: { owner?: string; status?: string } = {},
  fetchFn?: Fetch,
): Promise<ApiResult<JiraTicketSummary[]>> {
  const params = new URLSearchParams();
  if (filters.owner) params.set("owner", filters.owner);
  if (filters.status) params.set("status", filters.status);
  const query = params.toString();
  return request<JiraTicketSummary[]>(
    "GET",
    `/jira-tickets${query ? `?${query}` : ""}`,
    fetchFn,
  ).then((result) => {
    if (!result.ok) return result;
    if (Array.isArray(result.data) && result.data.every(isTicketSummary)) {
      return result;
    }
    return invalid("The response was not a Jira Ticket list.");
  });
}

export function getJiraTicket(
  key: string,
  fetchFn?: Fetch,
): Promise<ApiResult<JiraTicket>> {
  return request<unknown>(
    "GET",
    `/jira-tickets/${encodeURIComponent(key)}`,
    fetchFn,
  ).then((result) => {
    if (!result.ok) return result;
    return isTicket(result.data)
      ? { ok: true, data: result.data }
      : invalid("The response was not a Jira Ticket.");
  });
}

export function createReviewFromJira(
  ticketKey: string,
  platforms: Platform[],
  fetchFn?: Fetch,
): Promise<ApiResult<ReviewPackageCreated>> {
  return createReview(
    { entry_mode: "jira", ticket_key: ticketKey, platforms },
    fetchFn,
  );
}

export function createReviewManually(
  input: {
    ticketKey: string;
    title: string;
    description: string;
    changeContext: string;
    platforms: Platform[];
  },
  fetchFn?: Fetch,
): Promise<ApiResult<ReviewPackageCreated>> {
  return createReview(
    {
      entry_mode: "manual",
      ticket_key: input.ticketKey,
      manual_title: input.title,
      manual_description: input.description,
      manual_change_context: input.changeContext,
      platforms: input.platforms,
    },
    fetchFn,
  );
}

function createReview(
  body: unknown,
  fetchFn?: Fetch,
): Promise<ApiResult<ReviewPackageCreated>> {
  return request<unknown>("POST", "/review-packages", fetchFn, body).then(
    (result) => {
      if (!result.ok) return result;
      if (
        isObject(result.data) &&
        typeof result.data.review_id === "string" &&
        typeof result.data.jira_ticket_key === "string" &&
        isTicket(result.data.jira_snapshot)
      ) {
        return {
          ok: true,
          data: result.data as unknown as ReviewPackageCreated,
        };
      }
      return invalid("The response was not a created Review Package.");
    },
  );
}
