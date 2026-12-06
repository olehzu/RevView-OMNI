import { getSession, setSession } from "./auth/session";

const API_PREFIX = "/api/v1";

/** Builds the URL of an application API resource, e.g. apiPath('/health'). */
export function apiPath(resource: string): string {
  return resource.startsWith("/")
    ? `${API_PREFIX}${resource}`
    : `${API_PREFIX}/${resource}`;
}

/**
 * The client-side code for "no envelope came back": a refused connection, a body
 * that is not JSON, or a body that is not the section 8.2.3 envelope. The server
 * never sends it.
 */
export const API_UNREACHABLE = "API_UNREACHABLE";

/** The `error` of the section 8.2.3 envelope; `source` names an unavailable external system. */
export interface ApiError {
  code: string;
  message: string;
  source: string | null;
}

/** Either the envelope's `data` or its `error`, never both. */
export type ApiResult<T> =
  { ok: true; data: T } | { ok: false; error: ApiError };

/** The `fetch` the client calls; tests pass their own. */
export type Fetch = (input: string, init?: RequestInit) => Promise<Response>;

/** An API_UNREACHABLE result; `message` says what came back instead. */
export function unreachable(
  message = "No response envelope came back from the application.",
): { ok: false; error: ApiError } {
  return {
    ok: false,
    error: { code: API_UNREACHABLE, message, source: null },
  };
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function asApiError(value: unknown): ApiError | null {
  if (
    !isObject(value) ||
    typeof value.code !== "string" ||
    typeof value.message !== "string"
  ) {
    return null;
  }
  const source = value.source ?? null;
  if (source !== null && typeof source !== "string") {
    return null;
  }
  return { code: value.code, message: value.message, source };
}

/**
 * Reads the section 8.2.3 envelope once. `data` is taken only from a 2xx and
 * `error` only from a non-2xx; anything else is API_UNREACHABLE, so a failure is
 * never shown as success (section 8.2.1).
 */
export function parseEnvelope<T>(status: number, body: unknown): ApiResult<T> {
  if (!isObject(body)) {
    return unreachable();
  }
  const success = status >= 200 && status < 300;
  if (success && "data" in body && !("error" in body)) {
    return { ok: true, data: body.data as T };
  }
  if (!success && "error" in body && !("data" in body)) {
    const error = asApiError(body.error);
    if (error !== null) {
      return { ok: false, error };
    }
  }
  return unreachable();
}

/** Also used by file downloads, which do not read the JSON envelope. */
export const browserFetch: Fetch = async (input, init) => {
  const headers = new Headers(init?.headers);
  const session = getSession();
  if (session !== null)
    headers.set("Authorization", `Bearer ${session.access_token}`);
  const response = await fetch(input, { ...init, headers });
  if (response.status === 401) setSession(null);
  return response;
};

/**
 * Calls an API resource and reads its envelope. A rejected fetch or a body that
 * is not JSON gives API_UNREACHABLE.
 */
export async function request<T>(
  method: string,
  resource: string,
  fetchFn: Fetch = browserFetch,
  jsonBody?: unknown,
): Promise<ApiResult<T>> {
  let response: Response;
  try {
    const headers: Record<string, string> = { Accept: "application/json" };
    const session = getSession();
    if (session !== null)
      headers.Authorization = `Bearer ${session.access_token}`;
    const init: RequestInit = { method, headers };
    if (jsonBody !== undefined) {
      headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(jsonBody);
    }
    response = await fetchFn(apiPath(resource), init);
  } catch {
    return unreachable();
  }
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    return unreachable();
  }
  const result = parseEnvelope<T>(response.status, body);
  if (
    !result.ok &&
    (response.status === 401 || result.error.code === "DEMO_ACCESS_DENIED")
  ) {
    setSession(null);
  }
  return result;
}
