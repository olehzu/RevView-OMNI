import { Badge } from "../ui/Badge";
import { Button } from "../ui/Button";
import { Select, TextInput, TextArea } from "../ui/Field";
import { Alert } from "../ui/Alert";
import { useEffect, useState } from "react";
import type { ApiError } from "../api";
import { messageFor } from "../errors";
import type { Platform } from "../rev/reviewPackage";
import {
  afterFindingError,
  type AuthorPosition,
  editFinding,
  editRequest,
  type Finding,
  findingLocation,
  findingMessages,
  findingReferences,
  listFindings,
  mergedDescription,
  mergedLine,
  needsFollowUp,
  needsTraceableEvidence,
  possibleDuplicates,
  recordFinding,
  respondToFinding,
  TRACEABLE_EVIDENCE_PROMPT,
} from "./findings";
import type { ShownError } from "./SectionAssessmentPage";

function shown(error: ApiError, reviewId: string): ShownError {
  return {
    message: messageFor(error, findingMessages(reviewId)),
    code: error.code,
  };
}

/** The finding form: a new finding, or an edit of the open one named. */
interface Form {
  editing: Finding | null;
  checklistItem: string;
  filePath: string;
  line: string;
  description: string;
}

const EMPTY: Form = {
  editing: null,
  checklistItem: "",
  filePath: "",
  line: "",
  description: "",
};

/** The Author's response being written, per finding. */
interface Response {
  position: AuthorPosition | null;
  text: string;
}

/**
 * A Review Section's findings (UC-ASS-record-findings; design/ass.md): the list
 * with each Author Response, the finding form with the 2a prompt and the 3a
 * duplicate choice, and the Author's concur/dispute form. Until sign-in lands,
 * the page shows both the Reviewer's and the Author's forms. Server text is
 * rendered as text, never as HTML.
 */
function FindingsPanel({
  reviewId,
  platform,
  checklistItems,
  paths,
  editable,
  onBack,
}: {
  reviewId: string;
  platform: Platform;
  checklistItems: readonly string[];
  paths: readonly string[];
  /** The package is "Notified" (a convenience; the server decides). */
  editable: boolean;
  onBack: (error?: ShownError) => void;
}) {
  const [findings, setFindings] = useState<Finding[]>([]);
  const [form, setForm] = useState<Form>(EMPTY);
  const [duplicates, setDuplicates] = useState<Finding[]>([]);
  const [responses, setResponses] = useState<Record<string, Response>>({});
  const [errors, setErrors] = useState<ShownError[]>([]);
  const [offerReload, setOfferReload] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function load(): Promise<Finding[] | null> {
    const loaded = await listFindings(reviewId, platform);
    if (!loaded.ok) {
      setErrors([shown(loaded.error, reviewId)]);
      return null;
    }
    setFindings(loaded.data);
    return loaded.data;
  }

  useEffect(() => {
    // Loaded once per section; the page is keyed by review id and Platform.
    void load();
  }, []);

  async function reload() {
    setBusy(true);
    setErrors([]);
    setOfferReload(false);
    await load();
    setBusy(false);
  }

  /** Handles a refused change; returns the error to show, if any. */
  /**
   * Handles a refused change. `fromForm` says the finding form sent it, so a
   * reload may clear that form; an Author Response never clears it.
   */
  async function refused(
    error: ApiError,
    fromForm: boolean,
    latest?: () => Promise<void>,
  ) {
    const message = shown(error, reviewId);
    switch (afterFindingError(error.code)) {
      case "reload-sections":
      case "back-to-sections":
        onBack(message);
        return;
      case "reload-findings":
        await load();
        if (fromForm) {
          setForm(EMPTY);
        }
        break;
      case "offer-reload":
        setOfferReload(true);
        break;
      case "show-duplicates":
        if (latest) {
          await latest();
        }
        break;
      case "keep-form":
        break;
    }
    setErrors([message]);
  }

  const refs = findingReferences(form.checklistItem, form.filePath, form.line);

  async function save(confirmNew: boolean) {
    if (busy) {
      return;
    }
    setBusy(true);
    setErrors([]);
    setNotice(null);
    setOfferReload(false);
    if (form.editing === null) {
      const outcome = await recordFinding(reviewId, {
        platform,
        description: form.description,
        ...refs,
        confirm_new: confirmNew,
      });
      if (outcome.ok) {
        setDuplicates([]);
        setForm(EMPTY);
        await load();
        setNotice(
          `Finding ${outcome.data.finding_id} recorded. The review now needs follow-up.`,
        );
      } else {
        setDuplicates([]);
        await refused(outcome.error, true, async () => {
          const latest = await load();
          setDuplicates(possibleDuplicates(latest ?? findings, platform, refs));
        });
      }
    } else {
      const outcome = await editFinding(
        reviewId,
        form.editing.finding_id,
        editRequest(form.editing, form.description, refs),
      );
      if (outcome.ok) {
        setForm(EMPTY);
        await load();
        setNotice(`Finding ${outcome.data.finding_id} saved.`);
      } else {
        await refused(outcome.error, true);
      }
    }
    setBusy(false);
  }

  /** Edit an open finding; from the 3a prompt, its wording is merged with the new. */
  /**
   * Edit an open finding. From the 3a prompt it is a merge: the existing wording
   * and line, then the new ones, shown in the form for the Reviewer to confirm.
   */
  function edit(finding: Finding, merging: boolean) {
    setErrors([]);
    setNotice(null);
    setDuplicates([]);
    setForm({
      editing: finding,
      checklistItem: finding.checklist_item ?? "",
      filePath: finding.file_path ?? "",
      line: merging
        ? mergedLine(finding.line, form.line)
        : (finding.line ?? ""),
      description: merging
        ? mergedDescription(finding.description, form.description)
        : finding.description,
    });
  }

  async function respond(finding: Finding) {
    const response = responses[finding.finding_id];
    if (busy || response === undefined) {
      return;
    }
    setBusy(true);
    setErrors([]);
    setNotice(null);
    setOfferReload(false);
    const outcome = await respondToFinding(reviewId, finding.finding_id, {
      position: response.position as AuthorPosition,
      text: response.text,
      version: finding.version,
    });
    if (outcome.ok) {
      setResponses({
        ...responses,
        [finding.finding_id]: { position: null, text: "" },
      });
      await load();
      setNotice(
        `Response to ${finding.finding_id} saved: ${outcome.data.resolution_status}.`,
      );
    } else {
      await refused(outcome.error, false);
    }
    setBusy(false);
  }

  function respondWith(findingId: string, change: Partial<Response>) {
    const current = responses[findingId] ?? { position: null, text: "" };
    setResponses({ ...responses, [findingId]: { ...current, ...change } });
  }

  return (
    <section className="workspace-panel findings-panel" aria-label="Findings">
      <h2>Findings</h2>

      {errors.map((e) => (
        <Alert
          tone="danger"
          announcement="assertive"
          title={e.message}
          key={e.code}
        >
          <small>{e.code}</small>
          {offerReload && (
            <p>
              <Button
                type="button"
                onClick={() => void reload()}
                disabled={busy}
              >
                Reload
              </Button>
            </p>
          )}
          {duplicates.length > 0 && (
            <ul>
              {duplicates.map((d) => (
                <li key={d.finding_id}>
                  {d.finding_id}: {d.description}{" "}
                  <Button
                    type="button"
                    onClick={() => edit(d, true)}
                    disabled={busy}
                  >
                    Edit {d.finding_id}
                  </Button>
                </li>
              ))}
            </ul>
          )}
          {e.code === "FINDING_POSSIBLE_DUPLICATE" && (
            <Button
              type="button"
              onClick={() => void save(true)}
              disabled={busy}
            >
              Save as new
            </Button>
          )}
        </Alert>
      ))}

      {notice !== null && (
        <Alert tone="success" announcement="polite" title={notice} />
      )}

      {findings.length === 0 ? (
        <p>No findings in this section.</p>
      ) : (
        <ul className="findings">
          {findings.map((f) => {
            const response = responses[f.finding_id] ?? {
              position: null,
              text: "",
            };
            return (
              <li key={f.finding_id}>
                <p>
                  <strong>{f.finding_id}</strong>{" "}
                  <Badge tone={needsFollowUp(f) ? "warning" : "success"}>
                    {f.resolution_status}
                    {needsFollowUp(f) ? ", needs follow-up" : ""}
                  </Badge>{" "}
                  by {f.reviewer_identity}:{" "}
                  {f.checklist_item ?? "no Checklist Item"},{" "}
                  <code>{findingLocation(f)}</code>
                </p>
                <p className="finding-text">{f.description}</p>
                {f.author_position !== null && (
                  <p>
                    Author{" "}
                    {f.author_position === "concur" ? "concurs" : "disputes"}:{" "}
                    {f.author_response_text}
                  </p>
                )}
                {editable && f.resolution_status === "open" && (
                  <Button
                    type="button"
                    onClick={() => edit(f, false)}
                    disabled={busy}
                  >
                    Edit {f.finding_id}
                  </Button>
                )}
                {editable && (
                  <fieldset className="finding-form" disabled={busy}>
                    <legend>Author Response to {f.finding_id}</legend>
                    <div className="choices">
                      {(["concur", "dispute"] as const).map((p) => (
                        <label key={p}>
                          <input
                            type="radio"
                            name={`position-${f.finding_id}`}
                            checked={response.position === p}
                            onChange={() =>
                              respondWith(f.finding_id, { position: p })
                            }
                          />
                          {p}
                        </label>
                      ))}
                    </div>
                    <label>
                      Response
                      <TextArea
                        value={response.text}
                        onChange={(e) =>
                          respondWith(f.finding_id, { text: e.target.value })
                        }
                      />
                    </label>
                    <Button
                      type="button"
                      onClick={() => void respond(f)}
                      disabled={response.position === null}
                    >
                      Save response
                    </Button>
                  </fieldset>
                )}
              </li>
            );
          })}
        </ul>
      )}

      {editable && (
        <fieldset className="finding-form" disabled={busy}>
          <legend>
            {form.editing === null
              ? "Record finding"
              : `Edit ${form.editing.finding_id}`}
          </legend>
          <label>
            Checklist Item
            <Select
              value={form.checklistItem}
              onChange={(e) =>
                setForm({ ...form, checklistItem: e.target.value })
              }
            >
              <option value="">none</option>
              {checklistItems.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </Select>
          </label>
          <label>
            Changed File
            <Select
              value={form.filePath}
              onChange={(e) => setForm({ ...form, filePath: e.target.value })}
            >
              <option value="">none</option>
              {paths.map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </Select>
          </label>
          <label>
            Line
            <TextInput
              value={form.line}
              placeholder="42 or 40-48"
              onChange={(e) => setForm({ ...form, line: e.target.value })}
            />
          </label>
          <label>
            Description
            <TextArea
              value={form.description}
              onChange={(e) =>
                setForm({ ...form, description: e.target.value })
              }
            />
          </label>
          {needsTraceableEvidence(refs) && (
            <Alert tone="warning" title={TRACEABLE_EVIDENCE_PROMPT} />
          )}
          <div className="choices">
            <Button
              variant="primary"
              type="button"
              onClick={() => void save(false)}
            >
              {form.editing === null ? "Record finding" : "Save changes"}
            </Button>
            {form.editing !== null && (
              <Button type="button" onClick={() => setForm(EMPTY)}>
                Cancel
              </Button>
            )}
          </div>
        </fieldset>
      )}
    </section>
  );
}

export default FindingsPanel;
