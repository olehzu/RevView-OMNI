import { useEffect, useState } from "react";
import type { Platform } from "./reviewPackage";
import {
  getTicket,
  listTickets,
  ticketErrorMessage,
  type JiraTicket,
} from "./tickets";

const PLATFORMS: readonly Platform[] = ["common", "falcon", "phoenix"];

function TicketDashboard() {
  const [tickets, setTickets] = useState<JiraTicket[]>([]);
  const [selected, setSelected] = useState<JiraTicket | null>(null);
  const [reviewTicket, setReviewTicket] = useState<JiraTicket | null>(null);
  const [platforms, setPlatforms] = useState<Platform[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadTickets() {
    setBusy(true);
    setError(null);
    const result = await listTickets();
    if (result.ok) {
      setTickets(result.data);
      setSelected(null);
      setReviewTicket(null);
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
    setReviewTicket(null);
    const result = await getTicket(ticketKey);
    if (result.ok) {
      setSelected(result.data);
    } else {
      setSelected(null);
      setError(ticketErrorMessage(result.error));
    }
    setBusy(false);
  }

  function togglePlatform(platform: Platform) {
    setPlatforms((current) =>
      current.includes(platform)
        ? current.filter((value) => value !== platform)
        : [...current, platform],
    );
  }

  return (
    <section aria-labelledby="ticket-dashboard-heading">
      <h2 id="ticket-dashboard-heading">Jira Tickets</h2>
      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}
      <button type="button" onClick={() => void loadTickets()} disabled={busy}>
        Retry ticket list
      </button>
      {tickets.length === 0 && !error ? (
        <p>
          {busy ? "Loading tickets…" : "No synthetic tickets are available."}
        </p>
      ) : (
        <div className="ticket-grid">
          {tickets.map((ticket) => (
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
          </dl>
          <button
            type="button"
            onClick={() => {
              setReviewTicket(selected);
              setPlatforms([]);
            }}
          >
            Review
          </button>
        </section>
      )}

      {reviewTicket && (
        <section className="ticket-detail" aria-label="Create review package">
          <h3>Create review package for {reviewTicket.key}</h3>
          <p>{reviewTicket.title}</p>
          <fieldset>
            <legend>Platforms</legend>
            {PLATFORMS.map((platform) => (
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
          <button type="button" disabled>
            Create
          </button>
          <p className="alert" role="status">
            Creation is not enabled until durable PostgreSQL storage is
            configured.
          </p>
        </section>
      )}
    </section>
  );
}

export default TicketDashboard;
