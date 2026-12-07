import { useState } from "react";
import { messageFor } from "../errors";
import { downloadFile, downloadMessage } from "./exportArtifacts";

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
 * The committed files of an export or a closure, each a control that reads the
 * file back from SVN at that Revision and saves it (design/cls.md, download
 * amendment). Everything from the server is rendered as text, never as HTML.
 */
function DownloadList({
  reviewId,
  files,
  revision,
  onDownloadingChange,
}: {
  reviewId: string;
  files: string[];
  revision: string;
  onDownloadingChange?: (downloading: boolean) => void;
}) {
  const [downloading, setDownloading] = useState<string | null>(null);
  const [error, setError] = useState<{ message: string; code: string } | null>(
    null,
  );

  async function runDownload(name: string) {
    if (downloading !== null) {
      return;
    }
    setDownloading(name);
    onDownloadingChange?.(true);
    setError(null);
    const outcome = await downloadFile(reviewId, name, revision);
    if (outcome.ok) {
      saveBlob(outcome.data, name);
    } else {
      setError({
        message: messageFor(outcome.error, downloadMessage(reviewId)),
        code: outcome.error.code,
      });
    }
    setDownloading(null);
    onDownloadingChange?.(false);
  }

  return (
    <>
      <ul>
        {files.map((name) => (
          <li key={name}>
            <button
              type="button"
              onClick={() => void runDownload(name)}
              disabled={downloading !== null}
              title={`Download ${name} at Revision ${revision}`}
            >
              <code>{name}</code>
            </button>
            {downloading === name && <span> Downloading…</span>}
          </li>
        ))}
      </ul>
      {error && (
        <div className="error" role="alert">
          <p>{error.message}</p>
          <small>{error.code}</small>
        </div>
      )}
    </>
  );
}

export default DownloadList;
