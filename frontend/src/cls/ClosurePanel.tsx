import { type SubmitEvent, useEffect, useState } from "react";
import type { ApiError } from "../api";
import {
  listReviewSections,
  type ReviewSections,
  reviewDate,
} from "../ass/assessment";
import type { Finding } from "../ass/findings";
import { messageFor } from "../errors";
import { type ReviewPackage, safeLink } from "../rev/reviewPackage";
import DownloadList from "./DownloadList";
import { closedDownloadMessage } from "./exportArtifacts";
import {
  afterClosureError,
  blockingSections,
  canClose,
  type ClosureRecord,
  closeReview,
  closureMessages,
  dispositionRequired,
  type FinalStatus,
  finalStatusOptions,
  getClosure,
  listAllFindings,
  seenFrom,
  showsClosure,
} from "./closeReview";

interface ShownError {
  message: string;
  code: string;
}

/**
 * Close a review and retain its evidence (UC-CLS-close-review; design/cls.md).
 * "Notified": the Close review form. "Closure pending": the captured outcome and
 * Retry closing. "Closed": the closure view. The form's checks are a
 * convenience; the server's are the ones that count (section 8.2.5). Everything
 * from the server is rendered as text, never as HTML.
 */
function ClosurePanel({
  pkg,
  busy,
  onReload,
}: {
  pkg: ReviewPackage;
  busy: boolean;
  onReload: () => void;
}) {
  const [sections, setSections] = useState<ReviewSections | null>(null);
  const [findings, setFindings] = useState<Finding[] | null>(null);
  const [record, setRecord] = useState<ClosureRecord | null>(null);
  const [finalStatus, setFinalStatus] = useState<FinalStatus | "">("");
  const [disposition, setDisposition] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<ShownError | null>(null);

  async function loadInputs() {
    const [s, f] = await Promise.all([
      listReviewSections(pkg.review_id),
      listAllFindings(pkg.review_id),
    ]);
    if (s.ok) setSections(s.data);
    if (f.ok) setFindings(f.data);
    const failed = !s.ok ? s.error : !f.ok ? f.error : null;
    if (failed) show(failed, false);
  }

  async function loadRecord(): Promise<ClosureRecord | null> {
    const result = await getClosure(pkg.review_id);
    if (result.ok) {
      setRecord(result.data);
      return result.data;
    }
    if (result.error.code !== "CLOSURE_NOT_FOUND") show(result.error, true);
    return null;
  }

  function show(failure: ApiError, frozen: boolean) {
    setError({
      message: messageFor(failure, closureMessages(pkg.review_id, frozen)),
      code: failure.code,
    });
  }

  // Each load of the package reads what this status needs; an earlier reply is dropped.
  useEffect(() => {
    let current = true;
    setRecord(null);
    if (pkg.status === "Notified") {
      void Promise.all([
        listReviewSections(pkg.review_id),
        listAllFindings(pkg.review_id),
      ]).then(([s, f]) => {
        if (!current) return;
        setSections(s.ok ? s.data : null);
        setFindings(f.ok ? f.data : null);
      });
    } else if (pkg.status === "Closure pending" || pkg.status === "Closed") {
      void getClosure(pkg.review_id).then((r) => {
        if (current && r.ok) setRecord(r.data);
      });
    }
    return () => {
      current = false;
    };
  }, [pkg]);

  async function afterError(failure: ApiError) {
    switch (afterClosureError(failure.code)) {
      case "check-pending": {
        // Only a review that is now "Closure pending" has its outcome saved.
        const now = await getClosure(pkg.review_id);
        show(failure, now.ok && now.data.status === "Closure pending");
        onReload();
        return;
      }
      case "reload-package":
        show(failure, false);
        onReload();
        return;
      case "reload-sections":
      case "reload-sections-and-findings":
        show(failure, false);
        await loadInputs();
        return;
      case "reload-closure":
        show(failure, true);
        await loadRecord();
        return;
      default:
        show(failure, pkg.status === "Closure pending");
    }
  }

  async function close(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (sending || busy || sections === null || findings === null) return;
    if (finalStatus === "") return;
    setSending(true);
    setError(null);
    const outcome = await closeReview(pkg.review_id, {
      final_status: finalStatus,
      disposition: disposition.trim() === "" ? null : disposition,
      seen: seenFrom(sections, findings),
    });
    if (outcome.ok) {
      setRecord(outcome.data);
      onReload();
    } else {
      await afterError(outcome.error);
    }
    setSending(false);
  }

  async function retry() {
    if (sending || busy) return;
    setSending(true);
    setError(null);
    const outcome = await closeReview(pkg.review_id);
    if (outcome.ok) {
      setRecord(outcome.data);
      onReload();
    } else {
      await afterError(outcome.error);
    }
    setSending(false);
  }

  if (!showsClosure(pkg)) {
    return null;
  }
  const blocking = sections === null ? [] : blockingSections(sections);
  const needsDisposition = findings !== null && dispositionRequired(findings);
  const options = findings === null ? [] : finalStatusOptions(findings);
  const chosen = finalStatus !== "" && options.includes(finalStatus);

  return (
    <section aria-label="Close review">
      <h2>Review closure</h2>
      {error && (
        <div className="error" role="alert">
          <p>{error.message}</p>
          <small>{error.code}</small>
        </div>
      )}

      {pkg.status === "Notified" && record === null && (
        <form onSubmit={(e) => void close(e)}>
          {blocking.length > 0 && (
            <div className="alert">
              <p>These sections still block closure:</p>
              <ul>
                {blocking.map((b) => (
                  <li key={b}>{b}</li>
                ))}
              </ul>
            </div>
          )}
          <label>
            Final status{" "}
            <select
              value={chosen ? finalStatus : ""}
              onChange={(e) => setFinalStatus(e.target.value as FinalStatus)}
              required
            >
              <option value="" disabled>
                Choose…
              </option>
              {options.map((o) => (
                <option key={o} value={o}>
                  {o}
                </option>
              ))}
            </select>
          </label>
          {needsDisposition && (
            <label>
              Disposition (required while a finding is open or disputed){" "}
              <textarea
                value={disposition}
                onChange={(e) => setDisposition(e.target.value)}
                required
              />
            </label>
          )}
          <button
            type="submit"
            disabled={
              busy ||
              sending ||
              !canClose(pkg) ||
              !chosen ||
              (needsDisposition && disposition.trim() === "")
            }
          >
            {sending ? "Closing…" : "Close review"}
          </button>
        </form>
      )}

      {record && <ClosureView record={record} />}

      {pkg.status === "Closure pending" && (
        <button
          type="button"
          onClick={() => void retry()}
          disabled={busy || sending}
        >
          {sending ? "Retrying…" : "Retry closing"}
        </button>
      )}
    </section>
  );
}

/** The captured outcome; once "Closed", also where the evidence is retained
 * (specification section 8.1). Dates are shown in Central Time. */
function ClosureView({ record }: { record: ClosureRecord }) {
  const link =
    record.folder_link === null ? null : safeLink(record.folder_link);
  return (
    <div role="status">
      <dl className="facts">
        <dt>Status</dt>
        <dd>{record.status}</dd>
        <dt>Final status</dt>
        <dd>{record.final_status}</dd>
        <dt>Disposition</dt>
        <dd>{record.disposition ?? "none"}</dd>
        <dt>Closed by</dt>
        <dd>{record.closed_by}</dd>
        <dt>Date closed</dt>
        <dd>
          {record.closed_at_utc === null
            ? "not yet"
            : reviewDate(record.closed_at_utc)}
        </dd>
        {record.folder !== null && (
          <>
            <dt>SVN folder</dt>
            <dd>
              {link === null ? (
                <span>{record.folder_link ?? record.folder}</span>
              ) : (
                <a href={link} target="_blank" rel="noreferrer noopener">
                  {record.folder}
                </a>
              )}
            </dd>
            <dt>Revision</dt>
            <dd>{record.revision}</dd>
          </>
        )}
      </dl>
      <h3>Findings</h3>
      {record.findings_summary.findings.length === 0 ? (
        <p>No findings.</p>
      ) : (
        <ul>
          {record.findings_summary.findings.map((f) => (
            <li key={f.finding_id}>
              {f.finding_id} ({f.platform}): {f.resolution_status}, Author{" "}
              {f.author_position ?? "no response"}
            </li>
          ))}
        </ul>
      )}
      {record.files !== null && record.revision !== null && (
        <DownloadList
          reviewId={record.review_id}
          files={record.files}
          revision={record.revision}
          messages={closedDownloadMessage(record.review_id)}
        />
      )}
    </div>
  );
}

export default ClosurePanel;
