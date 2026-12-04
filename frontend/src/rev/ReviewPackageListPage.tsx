import { useEffect, useMemo, useState } from "react";
import type { ApiError } from "../api";
import { messageFor } from "../errors";
import {
  evidenceLabel,
  listReviewPackages,
  type ReviewPackage,
  type ReviewPackageStatus,
} from "./reviewPackage";

function errorMessage(error: ApiError): string {
  return messageFor(error, {});
}

function statusTone(status: ReviewPackageStatus): string {
  if (status === "In preparation") return "status status-blue";
  if (status === "Materials assembled") return "status status-green";
  return "status status-amber";
}

function PackageListPage({ onOpen }: { onOpen: (id: string) => void }) {
  const [packages, setPackages] = useState<ReviewPackage[]>([]);
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("All statuses");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void listReviewPackages().then((result) => {
      if (result.ok) setPackages(result.data);
      else setError(errorMessage(result.error));
    });
  }, []);

  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return packages.filter(
      (pkg) =>
        (status === "All statuses" || pkg.status === status) &&
        (!needle ||
          `${pkg.review_id} ${pkg.jira_ticket_key}`
            .toLowerCase()
            .includes(needle)),
    );
  }, [packages, query, status]);

  return (
    <div className="page-shell">
      <div className="page-heading">
        <div>
          <p className="eyebrow">Review workspace</p>
          <h1>Review packages</h1>
          <p className="muted">
            Track evidence, build validation, and checklist readiness.
          </p>
        </div>
      </div>
      <section
        className="panel filter-panel"
        aria-label="Filter review packages"
      >
        <label className="search-field">
          <span className="sr-only">Search packages</span>
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search by review ID or Jira ticket"
          />
        </label>
        <label>
          <span className="sr-only">Filter by status</span>
          <select
            value={status}
            onChange={(event) => setStatus(event.target.value)}
          >
            <option>All statuses</option>
            <option>In preparation</option>
            <option>Materials assembled</option>
            <option>Pending build validation</option>
          </select>
        </label>
        <span className="result-count">
          {visible.length} package{visible.length === 1 ? "" : "s"}
        </span>
      </section>
      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}
      <section className="panel package-table-panel">
        <div className="table-scroll">
          <table className="package-table">
            <thead>
              <tr>
                <th>Review package</th>
                <th>Status</th>
                <th>Evidence</th>
                <th>Changed files</th>
                <th>Builds</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {visible.map((pkg) => {
                const files = pkg.diffs.reduce(
                  (total, diff) => total + diff.changed_files.length,
                  0,
                );
                return (
                  <tr key={pkg.review_id}>
                    <td>
                      <button
                        className="link-button package-name"
                        type="button"
                        onClick={() => onOpen(pkg.review_id)}
                      >
                        {pkg.review_id}
                      </button>
                      <span className="ticket-key">{pkg.jira_ticket_key}</span>
                    </td>
                    <td>
                      <span className={statusTone(pkg.status)}>
                        {pkg.status}
                      </span>
                    </td>
                    <td>
                      <span
                        className={`evidence-dot evidence-${pkg.svn_evidence ?? "none"}`}
                      >
                        {evidenceLabel(pkg.svn_evidence)} SVN
                      </span>
                      <span
                        className={`evidence-dot evidence-${pkg.jenkins_evidence ?? "none"}`}
                      >
                        {evidenceLabel(pkg.jenkins_evidence)} Jenkins
                      </span>
                    </td>
                    <td>{files || "-"}</td>
                    <td>{pkg.jenkins_builds.length || "-"}</td>
                    <td>
                      <button
                        className="button button-small"
                        type="button"
                        onClick={() => onOpen(pkg.review_id)}
                      >
                        Open
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {visible.length === 0 && !error && (
            <div className="empty-state">
              <strong>No review packages found</strong>
              <span>Try a different search or status filter.</span>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

export default PackageListPage;
