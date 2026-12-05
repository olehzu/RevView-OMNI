import { useEffect, useState } from "react";
import {
  filterTickets,
  formatTicketTime,
  getTicket,
  listTickets,
  ticketErrorMessage,
  type JiraTicket,
  type JiraTicketSummary,
} from "./tickets";

function TicketDashboard({
  onReview,
}: {
  onReview: (ticket: JiraTicket) => void;
}) {
  const [tickets, setTickets] = useState<JiraTicketSummary[]>([]);
  const [selected, setSelected] = useState<JiraTicket | null>(null);
  const [ownerFilter, setOwnerFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadTickets() {
    setBusy(true);
    setError(null);
    const result = await listTickets();
    if (result.ok) {
      setTickets(result.data);
      setSelected(null);
    } else {
      setError(ticketErrorMessage(result.error));
    }
    setBusy(false);
  }

  useEffect(() => {
    void loadTickets();
  }, []);

  async function selectTicket(ticketKey: string) {
    setBusy(true);
    setError(null);
    const result = await getTicket(ticketKey);
    if (result.ok) {
      setSelected(result.data);
    } else {
      setSelected(null);
      setError(ticketErrorMessage(result.error));
    }
    setBusy(false);
  }

  const owners = [...new Set(tickets.map((ticket) => ticket.owner))];
  const statuses = [...new Set(tickets.map((ticket) => ticket.status))];
  const filteredTickets = filterTickets(
    tickets,
    ownerFilter || null,
    statusFilter || null,
  );

  return (
    <section aria-labelledby="ticket-dashboard-heading">
      <h1 id="ticket-dashboard-heading">Jira Tickets</h1>
      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}
      <button type="button" onClick={() => void loadTickets()} disabled={busy}>
        Retry ticket list
      </button>
      <div className="ticket-filters">
        <label>
          Owner
          <select
            value={ownerFilter}
            onChange={(event) => setOwnerFilter(event.currentTarget.value)}
          >
            <option value="">All owners</option>
            {owners.map((owner) => (
              <option key={owner} value={owner}>
                {owner}
              </option>
            ))}
          </select>
        </label>
        <label>
          Status
          <select
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.currentTarget.value)}
          >
            <option value="">All statuses</option>
            {statuses.map((status) => (
              <option key={status} value={status}>
                {status}
              </option>
            ))}
          </select>
        </label>
      </div>
      {filteredTickets.length === 0 && !error ? (
        <p>
          {busy
            ? "Loading tickets…"
            : tickets.length === 0
              ? "No synthetic tickets are available."
              : "No tickets match these filters."}
        </p>
      ) : (
        <div className="ticket-grid">
          {filteredTickets.map((ticket) => (
            <button
              type="button"
              className="ticket-tile"
              key={ticket.key}
              onClick={() => void selectTicket(ticket.key)}
              disabled={busy}
              aria-pressed={selected?.key === ticket.key}
            >
              <strong>{ticket.key}</strong>
              <span>{ticket.title}</span>
              <span>Status: {ticket.status}</span>
              <span>Owner: {ticket.owner}</span>
            </button>
          ))}
        </div>
      )}

      {selected && (
        <section className="ticket-detail" aria-label="Ticket details">
          <h3>{selected.key}</h3>
          <dl className="facts">
            <dt>Title</dt>
            <dd>{selected.title}</dd>
            <dt>Status</dt>
            <dd>{selected.status}</dd>
            <dt>Owner</dt>
            <dd>{selected.owner}</dd>
            <dt>Assignee</dt>
            <dd>{selected.assignee}</dd>
            <dt>Priority</dt>
            <dd>{selected.priority}</dd>
            <dt>Platforms</dt>
            <dd>{selected.platforms.join(", ")}</dd>
            <dt>Last update</dt>
            <dd>{formatTicketTime(selected.updated_at)}</dd>
            <dt>Description</dt>
            <dd>{selected.description || "No description provided."}</dd>
          </dl>
          <button type="button" onClick={() => onReview(selected)}>
            Review
          </button>
        </section>
      )}
    </section>
  );
}

export default TicketDashboard;
