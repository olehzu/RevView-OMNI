import { Badge } from "../ui/Badge";
import { ticketStatusTone } from "./statusTone";
import { Button } from "../ui/Button";
import { Field, Select } from "../ui/Field";
import { Alert } from "../ui/Alert";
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
      <header className="page-heading">
        <div>
          <p className="page-context">Review Preparation</p>
          <h1 id="ticket-dashboard-heading">Jira Tickets</h1>
        </div>
        <Button
          loading={busy && tickets.length === 0 && !error}
          disabled={busy}
          onClick={() => void loadTickets()}
        >
          Refresh tickets
        </Button>
      </header>
      {error && <Alert tone="danger" announcement="assertive" title={error} />}
      <div className="ticket-filters">
        <Field label="Owner">
          {(control) => (
            <Select
              {...control}
              value={ownerFilter}
              onChange={(event) => setOwnerFilter(event.currentTarget.value)}
            >
              <option value="">All owners</option>
              {owners.map((owner) => (
                <option key={owner} value={owner}>
                  {owner}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label="Status">
          {(control) => (
            <Select
              {...control}
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.currentTarget.value)}
            >
              <option value="">All statuses</option>
              {statuses.map((status) => (
                <option key={status} value={status}>
                  {status}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </div>
      {filteredTickets.length === 0 && !error ? (
        <p className="empty-state" role="status">
          {busy
            ? "Loading tickets…"
            : tickets.length === 0
              ? "No synthetic tickets are available."
              : "No tickets match these filters."}
        </p>
      ) : (
        <div className="ticket-grid">
          {filteredTickets.map((ticket) => (
            <Button
              type="button"
              className="ticket-tile"
              key={ticket.key}
              onClick={() => void selectTicket(ticket.key)}
              disabled={busy}
              aria-pressed={selected?.key === ticket.key}
            >
              <span className="ticket-tile-top">
                <strong>{ticket.key}</strong>
                <Badge tone={ticketStatusTone(ticket.status)}>
                  {ticket.status}
                </Badge>
              </span>
              <span className="ticket-title">{ticket.title}</span>
              <span className="ticket-owner">Owner: {ticket.owner}</span>
            </Button>
          ))}
        </div>
      )}

      {selected && (
        <section className="ticket-detail" aria-label="Ticket details">
          <h2>
            {selected.key}: {selected.title}
          </h2>
          <dl className="facts">
            <dt>Status</dt>
            <dd>
              <Badge tone={ticketStatusTone(selected.status)}>
                {selected.status}
              </Badge>
            </dd>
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
          <Button
            variant="primary"
            type="button"
            onClick={() => onReview(selected)}
          >
            Review
          </Button>
        </section>
      )}
    </section>
  );
}

export default TicketDashboard;
