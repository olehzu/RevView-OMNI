/** Demo credentials stay in memory, never localStorage, URLs, or the repository. */
export interface Session {
  access_token: string;
  user_id: string;
}

let session: Session | null = null;
const listeners = new Set<() => void>();

/** Email confirmation can redirect with provider tokens. Discard, never adopt them. */
export function withoutProviderTokens(href: string): string | null {
  const url = new URL(href);
  const fragment = new URLSearchParams(url.hash.slice(1));
  if (!fragment.has("access_token") && !fragment.has("refresh_token"))
    return null;
  return url.pathname + url.search;
}

export function getSession(): Session | null {
  return session;
}

export function setSession(next: Session | null): void {
  session = next;
  listeners.forEach((listener) => listener());
}

export function subscribeSession(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function isSession(value: unknown): value is Session {
  if (typeof value !== "object" || value === null) return false;
  const s = value as Partial<Session>;
  return (
    typeof s.access_token === "string" &&
    s.access_token.length > 0 &&
    typeof s.user_id === "string" &&
    s.user_id.length > 0
  );
}
