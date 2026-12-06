import {
  useState,
  useSyncExternalStore,
  type ReactNode,
  type SubmitEvent,
} from "react";
import { request } from "../api";
import AppLayout from "../AppLayout";
import { messageFor, type AreaMessages } from "../errors";
import { getSession, isSession, setSession, subscribeSession } from "./session";

const messages: AreaMessages = {
  AUTH_REJECTED: () =>
    "The request was not accepted. Check the shared test account's email and password.",
  AUTH_UNAVAILABLE: () =>
    "Sign-in is temporarily unavailable. Try again later.",
  AUTH_RATE_LIMITED: () => "Too many attempts. Please try again later.",
  DEMO_ACCESS_DENIED: () =>
    "Only the shared test account can access this demo. Ask your team for its sign-in details.",
};

function AuthPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setError("");
    setBusy(true);
    const result = await request<unknown>("POST", "/auth/sign-in", undefined, {
      email: email.trim(),
      password,
    });
    setPassword("");
    setBusy(false);
    if (!result.ok) setError(messageFor(result.error, messages));
    else if (isSession(result.data)) setSession(result.data);
    else setError("A valid sign-in session was not returned. Try again later.");
  }

  return (
    <AppLayout>
      <section className="auth-card" aria-labelledby="auth-title">
        <p className="auth-eyebrow">Synthetic demo</p>
        <h1 id="auth-title">Sign in to RevView/OMNI</h1>
        <p>Use the shared test account provided by your team.</p>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <form onSubmit={(event) => void submit(event)} className="auth-form">
          <label htmlFor="auth-email">Email</label>
          <input
            id="auth-email"
            type="email"
            autoComplete="username"
            required
            value={email}
            disabled={busy}
            onChange={(event) => setEmail(event.target.value)}
          />
          <label htmlFor="auth-password">Password</label>
          <input
            id="auth-password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            disabled={busy}
            onChange={(event) => setPassword(event.target.value)}
          />
          <button type="submit" disabled={busy}>
            {busy ? "Please wait…" : "Sign in"}
          </button>
        </form>
        <p className="auth-footnote">
          This workspace contains synthetic data. Reloading the page or an
          expired session requires signing in again.
        </p>
      </section>
    </AppLayout>
  );
}

export default function AuthGate({ children }: { children: ReactNode }) {
  const session = useSyncExternalStore(
    subscribeSession,
    getSession,
    getSession,
  );
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  async function signOut() {
    if (busy) return;
    setBusy(true);
    const result = await request("POST", "/auth/sign-out");
    // Always remove the browser credential and unmount all review data.
    setSession(null);
    setNotice(
      result.ok
        ? ""
        : "You are signed out of this page, but the sign-out service could not be reached. The provider session may remain valid until it expires.",
    );
    setBusy(false);
  }
  if (session === null)
    return (
      <>
        {notice && <p role="status">{notice}</p>}
        <AuthPage />
      </>
    );
  return (
    <>
      <div className="auth-toolbar">
        <span>Shared test account</span>
        <button type="button" disabled={busy} onClick={() => void signOut()}>
          {busy ? "Signing out…" : "Sign out"}
        </button>
      </div>
      {children}
    </>
  );
}
