import { useState } from "react";
import { messageFor } from "../errors";
import { type ReviewPackage, safeLink } from "../rev/reviewPackage";
import DownloadList from "./DownloadList";
import {
  canExport,
  downloadMessage,
  type ExportResult,
  exportArtifacts,
  exportMessages,
  reloadAfterExportError,
} from "./exportArtifacts";

/**
 * Export to SVN (UC-CLS-export-review-artifacts; design/cls.md). The button is
 * a convenience; the server's checks are the ones that count (section 8.2.5).
 * Everything from the server is rendered as text, never as HTML.
 */
function ExportPanel({
  pkg,
  busy,
  onReload,
}: {
  pkg: ReviewPackage;
  busy: boolean;
  onReload: () => void;
}) {
  const [exporting, setExporting] = useState(false);
  const [result, setResult] = useState<ExportResult | null>(null);
  const [error, setError] = useState<{ message: string; code: string } | null>(
    null,
  );
  const [downloading, setDownloading] = useState(false);

  async function runExport() {
    if (busy || exporting || downloading || !canExport(pkg)) {
      return;
    }
    setExporting(true);
    setError(null);
    setResult(null);
    const outcome = await exportArtifacts(pkg.review_id);
    if (outcome.ok) {
      setResult(outcome.data);
    } else {
      setError({
        message: messageFor(outcome.error, exportMessages(pkg.review_id)),
        code: outcome.error.code,
      });
      if (reloadAfterExportError(outcome.error.code)) {
        onReload();
      }
    }
    setExporting(false);
  }

  const link = result === null ? null : safeLink(result.folder_link);
  return (
    <section aria-label="Export to SVN">
      <button
        type="button"
        onClick={() => void runExport()}
        disabled={busy || exporting || downloading || !canExport(pkg)}
      >
        {exporting ? "Exporting…" : "Export to SVN"}
      </button>

      {error && (
        <div className="error" role="alert">
          <p>{error.message}</p>
          <small>{error.code}</small>
        </div>
      )}

      {result && (
        <div role="status">
          <p>Exported to SVN.</p>
          <dl className="facts">
            <dt>SVN folder</dt>
            <dd>
              {link === null ? (
                <span>{result.folder_link}</span>
              ) : (
                <a href={link} target="_blank" rel="noreferrer noopener">
                  {result.folder}
                </a>
              )}
            </dd>
            <dt>Revision</dt>
            <dd>{result.revision}</dd>
          </dl>
          <DownloadList
            reviewId={pkg.review_id}
            files={result.files}
            revision={result.revision}
            messages={downloadMessage(pkg.review_id)}
            onDownloadingChange={setDownloading}
          />
        </div>
      )}
    </section>
  );
}

export default ExportPanel;
