import { useEffect, useState } from "react";
import type { ApiError } from "../api";
import { messageFor } from "../errors";
import { formatBuildTime, type Platform, safeLink } from "../rev/reviewPackage";
import {
  ANSWERS,
  afterAssessmentError,
  assessmentMessages,
  assessmentRequest,
  canSave,
  type ComplianceAnswer,
  getReviewSection,
  type Grid,
  gridFrom,
  gridGaps,
  progressLabel,
  RESULT_NOT_APPLIED,
  RESULTS,
  type ReviewSectionView,
  reviewDate,
  type SaveResult,
  saveAssessment,
  type SectionResult,
} from "./assessment";
import FindingsPanel from "./FindingsPanel";

/** A message shown to the Reviewer, with its code in small text for support. */
export interface ShownError {
  message: string;
  code: string;
}

function shown(error: ApiError, reviewId: string): ShownError {
  return {
    message: messageFor(error, assessmentMessages(reviewId)),
    code: error.code,
  };
}

/**
 * Assessing one Review Section (UC-ASS-assess-review-section, steps 2-5; design/ass.md).
 * Everything from the server is rendered as text, never as HTML.
 */
function SectionAssessmentPage({
  reviewId,
  platform,
  onBack,
}: {
  reviewId: string;
  platform: Platform;
  /** Back to the section list, with an error to show there, if any. */
  onBack: (error?: ShownError) => void;
}) {
  const [view, setView] = useState<ReviewSectionView | null>(null);
  const [grid, setGrid] = useState<Grid>({});
  const [comments, setComments] = useState<Record<string, string>>({});
  const [result, setResult] = useState<SectionResult | null>(null);
  const [reason, setReason] = useState("");
  const [errors, setErrors] = useState<ShownError[]>([]);
  const [offerReload, setOfferReload] = useState(false);
  const [saved, setSaved] = useState<SaveResult | null>(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    setBusy(true);
    setErrors([]);
    setOfferReload(false);
    const loaded = await getReviewSection(reviewId, platform);
    setBusy(false);
    if (!loaded.ok) {
      if (afterAssessmentError(loaded.error.code) === "back-to-sections") {
        onBack(shown(loaded.error, reviewId));
        return;
      }
      setView(null);
      setErrors([shown(loaded.error, reviewId)]);
      return;
    }
    const data = loaded.data;
    const own = data.assessment;
    setView(data);
    setGrid(gridFrom(own, data.checklist_items));
    setComments(
      Object.fromEntries(
        (own?.files ?? []).map((f) => [f.path, f.comment ?? ""]),
      ),
    );
    setResult(own?.result ?? null);
    setReason(own?.reason ?? "");
  }

  useEffect(() => {
    // Loaded once per section; the page is keyed by review id and Platform.
    void load();
  }, []);

  async function save() {
    if (view === null || busy) {
      return;
    }
    setBusy(true);
    setErrors([]);
    setSaved(null);
    const paths = view.changed_files.map((f) => f.path);
    const outcome = await saveAssessment(
      reviewId,
      platform,
      assessmentRequest(paths, grid, comments, result, reason, view.version),
    );
    setBusy(false);
    if (outcome.ok) {
      setSaved(outcome.data);
      setView({
        ...view,
        assessment: outcome.data.assessment,
        version: outcome.data.assessment.version,
        gaps: outcome.data.gaps,
      });
      setResult(outcome.data.assessment.result);
      return;
    }
    const error = shown(outcome.error, reviewId);
    switch (afterAssessmentError(outcome.error.code)) {
      case "reload-sections":
      case "back-to-sections":
        onBack(error);
        return;
      case "offer-reload":
        setOfferReload(true);
        break;
      case "keep-form":
        break;
    }
    setErrors([error]);
  }

  function answer(path: string, item: string, value: string) {
    setGrid((current) => {
      const row = { ...current[path] };
      if (value === "") {
        delete row[item];
      } else {
        row[item] = value as ComplianceAnswer;
      }
      return { ...current, [path]: row };
    });
  }

  const paths = view?.changed_files.map((f) => f.path) ?? [];
  const gaps = view ? gridGaps(paths, view.checklist_items, grid) : [];
  const gapSet = new Set(gaps.map((g) => `${g.path}\n${g.checklist_item}`));
  const editable = view !== null && canSave(view.status);
  const others =
    view?.assessments.filter(
      (a) => a.reviewer_identity !== view.assessment?.reviewer_identity,
    ) ?? [];

  return (
    <>
      <button type="button" onClick={() => onBack()} disabled={busy}>
        Back to Review Sections
      </button>
      <h1>
        Review Section: {platform} ({reviewId})
      </h1>

      {errors.map((e, i) => (
        <div className="error" role="alert" key={i}>
          <p>{e.message}</p>
          <small>{e.code}</small>
          {offerReload && (
            <p>
              <button type="button" onClick={() => void load()} disabled={busy}>
                Reload
              </button>
            </p>
          )}
        </div>
      ))}

      {view && (
        <section aria-label="Review Section">
          {view.alerts.length > 0 && (
            <div className="alert" role="alert">
              <p>
                Some supporting material is missing or may be out of date. Tell
                the Author or ask for a correction before relying on it:
              </p>
              <ul>
                {view.alerts.map((a, i) => (
                  <li key={i}>{a.detail}</li>
                ))}
              </ul>
            </div>
          )}

          {!editable && (
            <p className="alert">
              This review is &quot;{view.status}&quot;, so it is not open for
              assessment. You can read it but not save.
            </p>
          )}

          <dl className="facts">
            <dt>Preselected Jenkins Build</dt>
            <dd>
              {view.preselected_build_summary
                ? `#${view.preselected_build_summary.build_number} ${view.preselected_build_summary.name} (${view.preselected_build_summary.result}), ${formatBuildTime(view.preselected_build_summary.built_at)}`
                : "none"}
            </dd>
            {view.assessment && (
              <>
                <dt>Your assessment</dt>
                <dd>
                  {view.assessment.state}, version {view.assessment.version},
                  Review Date {reviewDate(view.assessment.updated_at_utc)}
                </dd>
              </>
            )}
          </dl>

          <h2>Changed Files</h2>
          <ul>
            {view.changed_files.map((f) => {
              const link = safeLink(f.repository_link);
              return (
                <li key={f.path}>
                  <code>{f.path}</code>{" "}
                  {f.revision === null ? (
                    <span className="missing">no Revision</span>
                  ) : (
                    <>Revision {f.revision}</>
                  )}{" "}
                  {f.last_author !== null && <>by {f.last_author} </>}
                  {link !== null && (
                    <a href={link} target="_blank" rel="noreferrer noopener">
                      repository link
                    </a>
                  )}
                </li>
              );
            })}
          </ul>
          {view.diffs.map((d) => (
            <details key={d.category}>
              <summary>
                Diff ({d.platform}, {d.category})
              </summary>
              <pre>{d.diff}</pre>
            </details>
          ))}

          <h2>Checklist</h2>
          <div className="grid-scroll">
            <table className="assessment-grid">
              <thead>
                <tr>
                  <th>Changed File</th>
                  {view.checklist_items.map((item) => (
                    <th key={item}>{item}</th>
                  ))}
                  <th>Reviewer comment</th>
                </tr>
              </thead>
              <tbody>
                {paths.map((path) => (
                  <tr key={path}>
                    <td>
                      <code>{path.split("/").pop()}</code>
                    </td>
                    {view.checklist_items.map((item) => (
                      <td
                        key={item}
                        className={
                          gapSet.has(`${path}\n${item}`) ? "gap" : undefined
                        }
                      >
                        <select
                          aria-label={`${item}, ${path}`}
                          value={grid[path]?.[item] ?? ""}
                          disabled={!editable || busy}
                          onChange={(e) => answer(path, item, e.target.value)}
                        >
                          <option value="">-</option>
                          {ANSWERS.map((a) => (
                            <option key={a} value={a}>
                              {a}
                            </option>
                          ))}
                        </select>
                      </td>
                    ))}
                    <td>
                      <input
                        aria-label={`Reviewer comment, ${path}`}
                        value={comments[path] ?? ""}
                        disabled={!editable || busy}
                        onChange={(e) =>
                          setComments({ ...comments, [path]: e.target.value })
                        }
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>
            {progressLabel({
              state: view.assessment?.state ?? "unassessed",
              answered:
                paths.length * view.checklist_items.length - gaps.length,
              total: paths.length * view.checklist_items.length,
            })}
          </p>

          <fieldset disabled={!editable || busy}>
            <legend>Section result</legend>
            <label>
              <input
                type="radio"
                name="result"
                checked={result === null}
                onChange={() => setResult(null)}
              />{" "}
              none yet
            </label>
            {RESULTS.map((r) => (
              <label key={r}>
                <input
                  type="radio"
                  name="result"
                  checked={result === r}
                  onChange={() => setResult(r)}
                />{" "}
                {r}
              </label>
            ))}
            <label>
              Reason{result === "deferred" ? " (required for deferred)" : ""}
              <textarea
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
            </label>
          </fieldset>

          <button
            type="button"
            onClick={() => void save()}
            disabled={!editable || busy}
          >
            Save assessment
          </button>

          {saved && (
            <div
              className={saved.result_applied ? "notice" : "alert"}
              role="status"
            >
              {saved.result_applied ? (
                <p>Saved: {progressLabel(saved.progress)}.</p>
              ) : (
                <>
                  <p>{RESULT_NOT_APPLIED}</p>
                  <ul>
                    {saved.gaps.map((g) => (
                      <li key={`${g.path}\n${g.checklist_item}`}>
                        <code>{g.path.split("/").pop()}</code>:{" "}
                        {g.checklist_item}
                      </li>
                    ))}
                  </ul>
                </>
              )}
              {(saved.assessment.state === "fail" ||
                saved.assessment.state === "needs follow-up") && (
                <p>The review now needs follow-up. Record a finding below.</p>
              )}
            </div>
          )}

          {others.length > 0 && (
            <>
              <h2>Other Reviewers&apos; assessments</h2>
              <ul>
                {others.map((a) => (
                  <li key={a.reviewer_identity}>
                    {a.reviewer_identity}: {a.state}
                    {a.reason ? ` (${a.reason})` : ""}, Review Date{" "}
                    {reviewDate(a.updated_at_utc)}
                  </li>
                ))}
              </ul>
            </>
          )}

          <FindingsPanel
            reviewId={reviewId}
            platform={platform}
            checklistItems={view.checklist_items}
            paths={paths}
            editable={editable}
            onBack={onBack}
          />
        </section>
      )}
    </>
  );
}

export default SectionAssessmentPage;
