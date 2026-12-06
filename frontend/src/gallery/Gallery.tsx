import { useState } from "react";
import type { ReactNode } from "react";
import { Alert } from "../ui/Alert";
import { Badge } from "../ui/Badge";
import { Button } from "../ui/Button";
import { Field, Select, TextInput } from "../ui/Field";
import "./gallery.css";

const sections = [
  ["buttons", "Buttons"],
  ["badges", "Status badges"],
  ["alerts", "Alerts"],
  ["fields", "Form fields"],
];

const tickets = [
  {
    key: "TKT-1001",
    title: "Correct scheduler timing",
    owner: "Jordan Rivera",
    status: "In progress",
  },
  {
    key: "TKT-1002",
    title: "Clean up Platform configuration",
    owner: "Morgan Chen",
    status: "Open",
  },
  {
    key: "TKT-1004",
    title: "Update the test harness",
    owner: "Avery Okafor",
    status: "In progress",
  },
];

function Specimen({
  id,
  title,
  description,
  children,
}: {
  id: string;
  title: string;
  description: string;
  children: ReactNode;
}) {
  return (
    <section className="gallery-card" id={id} aria-labelledby={`${id}-heading`}>
      <header className="gallery-card-header">
        <h2 id={`${id}-heading`}>{title}</h2>
        <p>{description}</p>
      </header>
      <div className="gallery-card-content">{children}</div>
    </section>
  );
}

function Buttons() {
  const [selected, setSelected] = useState("");
  return (
    <>
      <div className="gallery-row">
        <Button variant="primary" onClick={() => setSelected("Primary")}>
          Primary
        </Button>
        <Button onClick={() => setSelected("Secondary")}>Secondary</Button>
        <Button variant="quiet" onClick={() => setSelected("Quiet")}>
          Quiet
        </Button>
        <Button variant="danger" onClick={() => setSelected("Danger")}>
          Danger
        </Button>
      </div>
      <div className="gallery-row">
        <Button disabled>Disabled</Button>
        <Button variant="primary" loading>
          Loading
        </Button>
      </div>
      <p className="gallery-inline-status" role="status">
        {selected
          ? `${selected} button activated.`
          : "Select a button to try it."}
      </p>
    </>
  );
}

function TicketDashboardPreview() {
  const [scenario, setScenario] = useState("ready");
  const [status, setStatus] = useState("all");
  const [selected, setSelected] = useState("");
  const [review, setReview] = useState("");
  const shown = tickets.filter(
    (ticket) => status === "all" || ticket.status === status,
  );
  const chosen = shown.find((ticket) => ticket.key === selected);

  return (
    <div className="gallery-dashboard">
      <div className="gallery-dashboard-toolbar">
        <Field label="Preview state">
          {(control) => (
            <Select
              {...control}
              value={scenario}
              onChange={(event) => {
                setScenario(event.target.value);
                setReview("");
              }}
            >
              <option value="ready">Loaded</option>
              <option value="loading">Loading</option>
              <option value="empty">No matching tickets</option>
              <option value="unavailable">Jira unavailable</option>
            </Select>
          )}
        </Field>
        <Field label="Status">
          {(control) => (
            <Select
              {...control}
              value={status}
              disabled={scenario !== "ready"}
              onChange={(event) => {
                setStatus(event.target.value);
                setReview("");
              }}
            >
              <option value="all">All statuses</option>
              <option value="Open">Open</option>
              <option value="In progress">In progress</option>
            </Select>
          )}
        </Field>
      </div>
      {scenario === "unavailable" && (
        <Alert tone="danger" title="Jira unavailable" announcement="assertive">
          Jira did not respond, so ticket information could not be verified.
        </Alert>
      )}
      {scenario === "loading" && (
        <div className="gallery-dashboard-state" role="status">
          <span className="ui-spinner" aria-hidden="true" /> Loading Jira
          Tickets…
        </div>
      )}
      {scenario === "empty" && (
        <div className="gallery-dashboard-state" role="status">
          No Jira Tickets match the current filters.
        </div>
      )}
      {scenario === "ready" && (
        <>
          <ul className="gallery-ticket-list" aria-label="Jira Tickets">
            {shown.map((ticket) => (
              <li key={ticket.key}>
                <button
                  type="button"
                  className="gallery-ticket"
                  aria-pressed={ticket.key === selected}
                  onClick={() => {
                    setSelected(ticket.key);
                    setReview("");
                  }}
                >
                  <span className="gallery-ticket-key">{ticket.key}</span>
                  <span className="gallery-ticket-name">
                    <strong>{ticket.title}</strong>
                    <small>{ticket.owner}</small>
                  </span>
                  <Badge tone={ticket.status === "Open" ? "neutral" : "info"}>
                    {ticket.status}
                  </Badge>
                </button>
              </li>
            ))}
          </ul>
          <div className="gallery-dashboard-actions">
            <span>
              {chosen
                ? `${chosen.key} selected`
                : "Select a Jira Ticket to start."}
            </span>
            <Button
              variant="primary"
              disabled={!chosen}
              onClick={() => setReview(selected)}
            >
              Review
            </Button>
          </div>
          {review && (
            <Alert
              tone="info"
              title={`Review preview for ${review}`}
              announcement="polite"
            >
              This example uses Synthetic Data. No Review Package was created.
            </Alert>
          )}
        </>
      )}
    </div>
  );
}

export default function Gallery() {
  return (
    <div className="component-gallery">
      <a className="gallery-skip" href="#gallery-main">
        Skip to components
      </a>
      <aside className="gallery-sidebar">
        <a className="gallery-brand" href="/?view=components">
          <span className="gallery-mark" aria-hidden="true">
            <span />
            <span />
          </span>
          <span>
            RevView<span className="gallery-brand-suffix">/OMNI</span>
          </span>
        </a>
        <nav aria-label="Gallery sections">
          <span className="gallery-nav-label">Components</span>
          {sections.map(([id, label]) => (
            <a key={id} href={`#${id}`}>
              {label}
            </a>
          ))}
          <span className="gallery-nav-label gallery-nav-patterns">
            Patterns
          </span>
          <a href="#dashboard">Ticket Dashboard</a>
        </nav>
        <a className="gallery-back" href="/">
          ← Back to application
        </a>
      </aside>
      <main className="gallery-main" id="gallery-main" tabIndex={-1}>
        <header className="gallery-page-header">
          <div className="gallery-eyebrow">
            <span aria-hidden="true" /> RevView design system
          </div>
          <h1>Component gallery</h1>
          <p>
            Review shared controls and their states before they reach a
            workflow.
          </p>
        </header>
        <div className="gallery-grid">
          <Specimen
            id="buttons"
            title="Buttons"
            description="Action hierarchy, loading, and disabled states."
          >
            <Buttons />
          </Specimen>
          <Specimen
            id="badges"
            title="Status badges"
            description="Review Package statuses with text and color."
          >
            <div className="gallery-row">
              <Badge>In preparation</Badge>
              <Badge tone="success">Materials assembled</Badge>
              <Badge tone="warning">Pending build validation</Badge>
              <Badge tone="info">Notified</Badge>
            </div>
          </Specimen>
          <Specimen
            id="alerts"
            title="Alerts"
            description="Feedback for evidence, exports, and failures."
          >
            <div className="gallery-stack">
              <Alert title="Synthetic Data">
                This workspace uses sample review evidence.
              </Alert>
              <Alert tone="success" title="Export complete">
                Review artifacts were committed to SVN.
              </Alert>
              <Alert tone="warning" title="Build evidence missing">
                No matching Jenkins Build was found.
              </Alert>
              <Alert tone="danger" title="SVN unavailable">
                Review evidence could not be retrieved.
              </Alert>
            </div>
          </Specimen>
          <Specimen
            id="fields"
            title="Form fields"
            description="Labeled controls with hints and validation."
          >
            <div className="gallery-stack">
              <Field
                label="Review Package ID"
                hint="Use the ID shown on the Review Package."
              >
                {(control) => <TextInput {...control} placeholder="rev-0001" />}
              </Field>
              <Field label="Platform">
                {(control) => (
                  <Select {...control} defaultValue="">
                    <option value="">Choose a Platform</option>
                    <option value="shared">Shared</option>
                    <option value="alpha">Alpha</option>
                    <option value="beta">Beta</option>
                  </Select>
                )}
              </Field>
              <Field
                label="Finding description"
                required
                error="Enter a description for the finding."
              >
                {(control) => <TextInput {...control} />}
              </Field>
              <Field label="SVN Revision">
                {(control) => (
                  <TextInput
                    {...control}
                    disabled
                    placeholder="Available after export"
                  />
                )}
              </Field>
            </div>
          </Specimen>
          <Specimen
            id="dashboard"
            title="Ticket Dashboard"
            description="An interactive example with Synthetic Data."
          >
            <TicketDashboardPreview />
          </Specimen>
        </div>
      </main>
    </div>
  );
}
