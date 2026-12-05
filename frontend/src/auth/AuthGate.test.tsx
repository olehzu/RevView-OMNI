import { afterEach, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import AuthGate from "./AuthGate";
import { setSession } from "./session";

afterEach(() => setSession(null));

it("shows sign-in and signup navigation without exposing the review workspace", () => {
  const html = renderToStaticMarkup(
    <AuthGate>
      <p>Private review data</p>
    </AuthGate>,
  );
  expect(html).toContain("Sign in to RevView/OMNI");
  expect(html).toContain("Create an account");
  expect(html).toContain('type="password"');
  expect(html).not.toContain("Private review data");
});

it("renders the shared-account workspace without embedding the credential", () => {
  setSession({ access_token: "synthetic-private-token", user_id: "demo-user" });
  const html = renderToStaticMarkup(
    <AuthGate>
      <p>Private review data</p>
    </AuthGate>,
  );
  expect(html).toContain("Private review data");
  expect(html).toContain("Sign out");
  expect(html).not.toContain("synthetic-private-token");
});
