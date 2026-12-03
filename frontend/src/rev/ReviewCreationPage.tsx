import { type SubmitEvent, useState } from "react";
import { type ApiError } from "../api";
import { messageFor } from "../errors";
import {
  createReviewPackage,
  PLATFORM_ORDER,
  type Platform,
  type ReviewPackage,
} from "./reviewPackage";
import { formatTicketTime, type JiraTicket } from "./tickets";

const CREATION_MESSAGES = {
  JIRA_UNAVAILABLE: () =>
    "Jira did not respond, so the ticket could not be verified. No package was created. Try again later.",
  JIRA_TICKET_NOT_FOUND: () =>
    "That Jira Ticket could not be found. Return to the dashboard and select another ticket.",
  JIRA_TICKET_INCOMPLETE: () =>
    "This Jira Ticket is missing its description. Select a Jira Ticket that includes a description, then try again.",
  PLATFORM_UNSUPPORTED: (error: ApiError) =>
    error.message || "Choose one or more supported Platforms.",
  REVIEW_PACKAGE_ID_CONFLICT: () =>
    "The package id conflicted with an existing package. Try Create again.",
} as const;

function ReviewCreationPage({
  ticket,
  onBack,
  onCreated,
}: {
  ticket: JiraTicket;
  onBack: () => void;
  onCreated: (pkg: ReviewPackage) => void;
}) {
  const [platforms, setPlatforms] = useState<Platform[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ message: string; code: string } | null>(
    null,
  );

  function togglePlatform(platform: Platform) {
    setPlatforms((current) =>
      current.includes(platform)
        ? current.filter((value) => value !== platform)
        : [...current, platform],
    );
  }

  async function create(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) {
      return;
    }
    setBusy(true);
    setError(null);
    const result = await createReviewPackage(ticket.key, platforms);
    if (result.ok) {
      onCreated(result.data);
      return;
    }
    setError({
      message: messageFor(result.error, CREATION_MESSAGES),
      code: result.error.code,
    });
    setBusy(false);
  }

  return (
    <section aria-labelledby="create-review-heading">
      <button type="button" onClick={onBack} disabled={busy}>
        Back to dashboard
      </button>
      <h1 id="create-review-heading">Create review package</h1>
      <h2>
        {ticket.key}: {ticket.title}
      </h2>
      <dl className="facts">
        <dt>Status</dt>
        <dd>{ticket.status}</dd>
        <dt>Owner</dt>
        <dd>{ticket.owner}</dd>
        <dt>Assignee</dt>
        <dd>{ticket.assignee}</dd>
        <dt>Priority</dt>
        <dd>{ticket.priority}</dd>
        <dt>Platforms</dt>
        <dd>{ticket.platforms.join(", ")}</dd>
        <dt>Last update</dt>
        <dd>{formatTicketTime(ticket.updated_at)}</dd>
        <dt>Description</dt>
        <dd>{ticket.description || "No description provided."}</dd>
      </dl>

      {error && (
        <div className="error" role="alert">
          <p>{error.message}</p>
          <small>{error.code}</small>
        </div>
      )}
      <form onSubmit={(event) => void create(event)}>
        <fieldset>
          <legend>Platforms for this review</legend>
          {PLATFORM_ORDER.map((platform) => (
            <label className="platform-choice" key={platform}>
              <input
                type="checkbox"
                checked={platforms.includes(platform)}
                onChange={() => togglePlatform(platform)}
              />
              {platform}
            </label>
          ))}
        </fieldset>
        <button type="submit" disabled={busy || platforms.length === 0}>
          {busy ? "Creating…" : "Create"}
        </button>
      </form>
    </section>
  );
}

export default ReviewCreationPage;
