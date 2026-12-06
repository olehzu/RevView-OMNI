import { afterEach, describe, expect, it, vi } from "vitest";
import { browserFetch, request, type Fetch } from "../api";
import { getSession, isSession, setSession, subscribeSession } from "./session";

afterEach(() => {
  setSession(null);
  vi.unstubAllGlobals();
});

describe("demo authentication", () => {
  it("sends the bearer token on the browser fetch used for file downloads", async () => {
    setSession({ access_token: "synthetic-token", user_id: "demo" });
    const fetchMock = vi.fn(
      async (_input: RequestInfo | URL, _init?: RequestInit) =>
        new Response("file bytes", { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const path =
      "/api/v1/review-packages/rev-1/export/files/checklist.xlsx?revision=5";
    const response = await browserFetch(path, { method: "GET" });
    expect(await response.text()).toBe("file bytes");
    expect(fetchMock.mock.calls[0]?.[0]).toBe(path);
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(new Headers(init.headers).get("Authorization")).toBe(
      "Bearer synthetic-token",
    );
  });

  it("clears expired credentials on a file-download response", async () => {
    setSession({ access_token: "expired", user_id: "demo" });
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response("unauthorized", { status: 401 })),
    );
    await browserFetch(
      "/api/v1/review-packages/rev-1/export/files/checklist.xlsx?revision=5",
      { method: "GET" },
    );
    expect(getSession()).toBeNull();
  });

  it("rejects malformed sessions", () => {
    expect(isSession({ access_token: "", user_id: "demo" })).toBe(false);
    expect(isSession({ access_token: "token" })).toBe(false);
    expect(isSession({ access_token: "token", user_id: "demo" })).toBe(true);
  });

  it("adds the token to API calls, including export", async () => {
    setSession({ access_token: "synthetic-token", user_id: "demo" });
    const fetchFn: Fetch = async (url, init) => {
      expect(url).toBe("/api/v1/review-packages/rev-1/export");
      expect(init?.headers).toMatchObject({
        Authorization: "Bearer synthetic-token",
      });
      return new Response(JSON.stringify({ data: {} }), { status: 200 });
    };
    await request("POST", "/review-packages/rev-1/export", fetchFn);
  });

  it("clears the session on expiry so the workspace unmounts", async () => {
    setSession({ access_token: "expired", user_id: "demo" });
    let changes = 0;
    const unsubscribe = subscribeSession(() => changes++);
    const fetchFn: Fetch = async () =>
      new Response(
        JSON.stringify({
          error: { code: "AUTH_REJECTED", message: "Sign in", source: null },
        }),
        { status: 401 },
      );
    await request("GET", "/jira-tickets", fetchFn);
    expect(getSession()).toBeNull();
    expect(changes).toBe(1);
    unsubscribe();
  });

  it("does not discard an authorized session during a provider outage", async () => {
    setSession({ access_token: "synthetic-token", user_id: "demo" });
    const fetchFn: Fetch = async () =>
      new Response(
        JSON.stringify({
          error: {
            code: "AUTH_UNAVAILABLE",
            message: "Unavailable",
            source: null,
          },
        }),
        { status: 503 },
      );
    await request("GET", "/jira-tickets", fetchFn);
    expect(getSession()?.user_id).toBe("demo");
  });
});
