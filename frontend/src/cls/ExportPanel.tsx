import { Button } from "../ui/Button";
import { Alert } from "../ui/Alert";
import { useState } from "react";
import { messageFor } from "../errors";
import { type ReviewPackage, safeLink } from "../rev/reviewPackage";
import {
  canExport,
  downloadFile,
  downloadMessage,
  type ExportResult,
  exportArtifacts,
  exportMessages,
  reloadAfterExportError,
} from "./exportArtifacts";

/** Saves the file under its name through a temporary object URL. */
function saveBlob(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = name;
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  // Revoked after the click has started the download, not in the same tick.
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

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
  const [downloading, setDownloading] = useState<string | null>(null);
  const [downloadError, setDownloadError] = useState<{
    message: string;
    code: string;
  } | null>(null);

  async function runDownload(name: string, revision: string) {
    if (downloading !== null) {
      return;
    }
    setDownloading(name);
    setDownloadError(null);
    const outcome = await downloadFile(pkg.review_id, name, revision);
    if (outcome.ok) {
      saveBlob(outcome.data, name);
    } else {
      setDownloadError({
        message: messageFor(outcome.error, downloadMessage(pkg.review_id)),
        code: outcome.error.code,
      });
    }
    setDownloading(null);
  }

  async function runExport() {
    if (busy || exporting || downloading !== null || !canExport(pkg)) {
      return;
    }
    setExporting(true);
    setError(null);
    setResult(null);
    setDownloadError(null);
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
    <section
      className="workspace-panel export-panel"
      aria-labelledby="export-heading"
    >
      <h2 id="export-heading">Review artifacts</h2>
      <Button
        variant={canExport(pkg) ? "primary" : "secondary"}
        loading={exporting}
        type="button"
        onClick={() => void runExport()}
        disabled={busy || exporting || downloading !== null || !canExport(pkg)}
      >
        {exporting ? "Exporting…" : "Export to SVN"}
      </Button>

      {error && (
        <Alert tone="danger" announcement="assertive" title={error.message}>
          <small>{error.code}</small>
        </Alert>
      )}

      {result && (
        <div className="export-result">
          <Alert
            tone="success"
            announcement="polite"
            title="Exported to SVN."
          />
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
          <ul className="export-file-list">
            {result.files.map((name) => (
              <li key={name}>
                <Button
                  type="button"
                  onClick={() => void runDownload(name, result.revision)}
                  loading={downloading === name}
                  disabled={downloading !== null}
                  title={`Download ${name} at Revision ${result.revision}`}
                >
                  <code>{name}</code>
                </Button>
              </li>
            ))}
          </ul>
          {downloadError && (
            <Alert
              tone="danger"
              announcement="assertive"
              title={downloadError.message}
            >
              <small>{downloadError.code}</small>
            </Alert>
          )}
        </div>
      )}
    </section>
  );
}

export default ExportPanel;
