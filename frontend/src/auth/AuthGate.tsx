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
    "The request was not accepted. Check your email and password, or confirm your email before signing in.",
  AUTH_UNAVAILABLE: () =>
    "Sign-in is temporarily unavailable. Try again later.",
  AUTH_RATE_LIMITED: () => "Too many attempts. Please try again later.",
  DEMO_ACCESS_DENIED: () =>
    "Only the shared test account can access this demo. Ask your team for its sign-in details.",
};

function AuthPage() {
  const [mode, setMode] = useState<"sign-in" | "sign-up">("sign-in");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const signup = mode === "sign-up";

  function switchMode() {
    setMode(signup ? "sign-in" : "sign-up");
    setPassword("");
    setConfirmation("");
    setError("");
    setNotice("");
  }

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setError("");
    setNotice("");
    if (signup && password !== confirmation) {
      setError("The passwords do not match.");
      return;
    }
    setBusy(true);
    const result = await request<unknown>("POST", `/auth/${mode}`, undefined, {
      email: email.trim(),
      password,
    });
    setPassword("");
    setConfirmation("");
    setBusy(false);
    if (!result.ok) {
      setError(messageFor(result.error, messages));
    } else if (signup) {
      setNotice(
        "If registration was accepted, follow any confirmation email, then sign in. Demo access remains limited to the shared test account.",
      );
      setMode("sign-in");
    } else if (isSession(result.data)) {
      setSession(result.data);
    } else {
      setError("A valid sign-in session was not returned. Try again later.");
    }
  }

  return (
    <AppLayout>
      <section className="auth-card" aria-labelledby="auth-title">
        <p className="auth-eyebrow">Synthetic demo</p>
        <h1 id="auth-title">
          {signup ? "Create an account" : "Sign in to RevView/OMNI"}
        </h1>
        <p>
          {signup
            ? "Registration does not grant demo access. Only the shared test account can open the review workspace."
            : "Use the shared test account provided by your team."}
        </p>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        {notice && (
          <p className="auth-notice" role="status">
            {notice}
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
            autoComplete={signup ? "new-password" : "current-password"}
            required
            value={password}
            disabled={busy}
            onChange={(event) => setPassword(event.target.value)}
          />
          {signup && (
            <>
              <label htmlFor="auth-confirmation">Confirm password</label>
              <input
                id="auth-confirmation"
                type="password"
                autoComplete="new-password"
                required
                value={confirmation}
                disabled={busy}
                onChange={(event) => setConfirmation(event.target.value)}
              />
            </>
          )}
          <button type="submit" disabled={busy}>
            {busy ? "Please wait…" : signup ? "Create account" : "Sign in"}
          </button>
        </form>
        <button
          className="auth-switch"
          type="button"
          disabled={busy}
          onClick={switchMode}
        >
          {signup ? "Back to sign in" : "Create an account"}
        </button>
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
