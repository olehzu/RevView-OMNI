import { type FormEvent, useEffect, useMemo, useState } from "react";
import type { ApiError } from "../api";
import { messageFor } from "../errors";
import {
  createReviewFromJira,
  createReviewManually,
  getJiraTicket,
  listJiraTickets,
  type JiraTicket,
  type JiraTicketSummary,
} from "./jira";

const jiraMessages = {
  JIRA_UNAVAILABLE: () =>
    "Jira did not respond, so ticket information could not be verified. No Jira data is treated as current.",
  JIRA_TICKET_NOT_FOUND: () =>
    "That Jira Ticket could not be found. Select another ticket from the dashboard.",
};

function JiraDashboardPage({ onCreated }: { onCreated: (id: string) => void }) {
  const [tickets, setTickets] = useState<JiraTicketSummary[]>([]);
  const [selected, setSelected] = useState<JiraTicket | null>(null);
  const [owner, setOwner] = useState("All owners");
  const [status, setStatus] = useState("All statuses");
  const [query, setQuery] = useState("");
  const [unavailable, setUnavailable] = useState(false);
  const [manual, setManual] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  async function loadTickets() {
    setBusy(true);
    setError(null);
    const result = await listJiraTickets({
      owner: owner === "All owners" ? undefined : owner,
      status: status === "All statuses" ? undefined : status,
    });
    if (result.ok) {
      setTickets(result.data);
      setUnavailable(false);
    } else {
      setUnavailable(result.error.code === "JIRA_UNAVAILABLE");
      setError(result.error);
    }
    setBusy(false);
  }

  useEffect(() => {
    void loadTickets();
  }, [owner, status]);

  const owners = useMemo(
    () => ["All owners", ...new Set(tickets.map((ticket) => ticket.owner))],
    [tickets],
  );
  const visible = tickets.filter((ticket) =>
    `${ticket.key} ${ticket.title}`.toLowerCase().includes(query.toLowerCase()),
  );

  async function openTicket(key: string) {
    setBusy(true);
    setError(null);
    const result = await getJiraTicket(key);
    if (result.ok) setSelected(result.data);
    else setError(result.error);
    setBusy(false);
  }

  async function review() {
    if (!selected) return;
    setBusy(true);
    setError(null);
    const result = await createReviewFromJira(selected.key, selected.platforms);
    if (result.ok) onCreated(result.data.review_id);
    else setError(result.error);
    setBusy(false);
  }

  return (
    <div className="page-shell">
      <div className="page-heading">
        <div>
          <p className="eyebrow">Review preparation</p>
          <h1>Jira tickets</h1>
          <p className="muted">
            Select a ticket to bring its approved context into a new review.
          </p>
        </div>
        <button
          className="button"
          type="button"
          onClick={() => setManual(true)}
        >
          Enter Manually
        </button>
      </div>
      {error && (
        <div className="error" role="alert">
          <p>{messageFor(error, jiraMessages)}</p>
          <small>{error.code}</small>
        </div>
      )}
      {unavailable && (
        <div className="alert" role="status">
          Jira is unavailable. No Jira data is being treated as current.
          <button
            className="link-button"
            type="button"
            onClick={() => void loadTickets()}
          >
            Retry
          </button>
        </div>
      )}
      <section className="panel filter-panel" aria-label="Filter Jira tickets">
        <label className="search-field">
          <span className="sr-only">Search tickets</span>
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search key or title"
          />
        </label>
        <label>
          <span className="sr-only">Filter by owner</span>
          <select
            value={owner}
            onChange={(event) => setOwner(event.target.value)}
          >
            {owners.map((value) => (
              <option key={value}>{value}</option>
            ))}
          </select>
        </label>
        <label>
          <span className="sr-only">Filter by status</span>
          <select
            value={status}
            onChange={(event) => setStatus(event.target.value)}
          >
            <option>All statuses</option>
            <option>Open</option>
            <option>In Progress</option>
          </select>
        </label>
        <span className="result-count">{visible.length} tickets</span>
      </section>
      <section className="ticket-grid" aria-label="Jira ticket dashboard">
        {visible.map((ticket) => (
          <article
            className={`ticket-tile ${selected?.key === ticket.key ? "selected" : ""}`}
            key={ticket.key}
          >
            <button
              className="tile-select"
              type="button"
              onClick={() => void openTicket(ticket.key)}
            >
              <span className="ticket-key">{ticket.key}</span>
              <h2>{ticket.title}</h2>
              <span className="status status-blue">{ticket.status}</span>
              <dl>
                <dt>Owner</dt>
                <dd>{ticket.owner}</dd>
                <dt>Priority</dt>
                <dd>{ticket.priority}</dd>
              </dl>
            </button>
          </article>
        ))}
      </section>
      {selected && (
        <section
          className="panel ticket-detail"
          aria-label="Selected Jira ticket"
        >
          <div>
            <p className="eyebrow">Selected ticket</p>
            <h2>
              {selected.key}: {selected.title}
            </h2>
            <p>{selected.description}</p>
            <p className="muted">
              Assignee: {selected.assignee ?? "Unassigned"} · Platforms:{" "}
              {selected.platforms.join(", ")}
            </p>
          </div>
          <button
            className="button button-primary"
            type="button"
            disabled={busy}
            onClick={() => void review()}
          >
            {busy ? "Creating..." : "Review"}
          </button>
        </section>
      )}
      {manual && (
        <ManualEntry onCancel={() => setManual(false)} onCreated={onCreated} />
      )}
    </div>
  );
}

function ManualEntry({
  onCancel,
  onCreated,
}: {
  onCancel: () => void;
  onCreated: (id: string) => void;
}) {
  const [values, setValues] = useState({
    ticketKey: "",
    title: "",
    description: "",
    changeContext: "",
  });
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    const result = await createReviewManually({
      ...values,
      platforms: ["shared"],
    });
    if (result.ok) onCreated(result.data.review_id);
    else setError(result.error);
    setBusy(false);
  }
  return (
    <div className="modal-backdrop">
      <form
        className="panel manual-dialog"
        onSubmit={(event) => void submit(event)}
      >
        <p className="eyebrow">Jira unavailable</p>
        <h2>Enter review context manually</h2>
        <p className="muted">
          These values are marked as manual and Jira evidence remains
          unavailable.
        </p>
        {error && (
          <div className="error" role="alert">
            {messageFor(error, jiraMessages)}
          </div>
        )}
        {(["ticketKey", "title", "description", "changeContext"] as const).map(
          (field) => (
            <label key={field}>
              {field === "ticketKey"
                ? "Ticket key"
                : field === "changeContext"
                  ? "Change context"
                  : field[0].toUpperCase() + field.slice(1)}
              {field === "description" || field === "changeContext" ? (
                <textarea
                  required
                  value={values[field]}
                  onChange={(event) =>
                    setValues({ ...values, [field]: event.target.value })
                  }
                />
              ) : (
                <input
                  required
                  value={values[field]}
                  onChange={(event) =>
                    setValues({ ...values, [field]: event.target.value })
                  }
                />
              )}
            </label>
          ),
        )}
        <div className="dialog-actions">
          <button className="button" type="button" onClick={onCancel}>
            Cancel
          </button>
          <button
            className="button button-primary"
            disabled={busy}
            type="submit"
          >
            {busy ? "Creating..." : "Create review"}
          </button>
        </div>
      </form>
    </div>
  );
}

export default JiraDashboardPage;
