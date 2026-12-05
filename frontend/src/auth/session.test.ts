import { afterEach, describe, expect, it } from "vitest";
import { request, type Fetch } from "../api";
import {
  getSession,
  isSession,
  setSession,
  subscribeSession,
  withoutProviderTokens,
} from "./session";

afterEach(() => setSession(null));

describe("demo authentication", () => {
  it("discards confirmation URL tokens without establishing a session", () => {
    expect(
      withoutProviderTokens(
        "https://demo.example.invalid/?review=rev-1#access_token=private&refresh_token=private",
      ),
    ).toBe("/?review=rev-1");
    expect(
      withoutProviderTokens("https://demo.example.invalid/#checklist"),
    ).toBeNull();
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
