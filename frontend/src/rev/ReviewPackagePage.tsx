import { Badge } from "../ui/Badge";
import { reviewStatusTone } from "./statusTone";
import { Button } from "../ui/Button";
import { Field, TextInput } from "../ui/Field";
import { Alert } from "../ui/Alert";
import { type SubmitEvent, useEffect, useRef, useState } from "react";
import type { ApiError } from "../api";
import {
  assessmentMessages,
  isResolved,
  listReviewSections,
  progressLabel,
  type ReviewSections,
} from "../ass/assessment";
import SectionAssessmentPage from "../ass/SectionAssessmentPage";
import ExportPanel from "../cls/ExportPanel";
import { messageFor } from "../errors";
import {
  afterAssembleError,
  assembleMaterials,
  canAssemble,
  type ChangedFile,
  type Evidence,
  evidenceLabel,
  formatBuildTime,
  getReviewPackage,
  groupDiffs,
  initialReviewId,
  noMatchingBuild,
  type Platform,
  type ReviewPackage,
  reviewPackageMessages,
  safeLink,
} from "./reviewPackage";

/** A message shown to the Author, with its code in small text for support. */
interface ShownError {
  message: string;
  code: string;
}

function shown(error: ApiError, reviewId: string): ShownError {
  return {
    message: messageFor(error, reviewPackageMessages(reviewId)),
    code: error.code,
  };
}

/**
 * The review package page (UC-REV-assemble-materials; design/rev.md). Everything
 * from the server is rendered as text, never as HTML.
 */
function ReviewPackagePage({
  openReviewId,
  autoAssemble = false,
  onBackToDashboard,
}: {
  openReviewId?: string;
  autoAssemble?: boolean;
  onBackToDashboard: () => void;
}) {
  const [reviewId, setReviewId] = useState(
    () => openReviewId ?? initialReviewId(window.location.search),
  );
  const [pkg, setPkg] = useState<ReviewPackage | null>(null);
  const [errors, setErrors] = useState<ShownError[]>([]);
  const [busy, setBusy] = useState(false);
  const [assessing, setAssessing] = useState<Platform | null>(null);
  const openedFor = useRef<string | null>(null);

  async function loadPackage(id: string, startAssembly = false) {
    setBusy(true);
    setErrors([]);
    const result = await getReviewPackage(id);
    // On a failed Load the package on screen would not be the one asked for.
    setPkg(result.ok ? result.data : null);
    if (!result.ok) {
      setErrors([shown(result.error, id)]);
    } else if (startAssembly && canAssemble(result.data)) {
      await runAssembly(id);
    }
    setBusy(false);
  }

  async function runAssembly(id: string) {
    const result = await assembleMaterials(id);
    if (result.ok) {
      setPkg(result.data);
    } else {
      const messages = [shown(result.error, id)];
      const next = afterAssembleError(result.error.code);
      if (next === "clear") {
        setPkg(null);
      } else if (next === "reload") {
        const reload = await getReviewPackage(id);
        if (reload.ok) {
          setPkg(reload.data);
        } else {
          // Never leave stale evidence on screen.
          messages.push(shown(reload.error, id));
          setPkg(null);
        }
      }
      setErrors(messages);
    }
  }

  async function load(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const id = reviewId.trim();
    if (id === "" || busy) {
      return;
    }
    await loadPackage(id);
  }

  async function assemble() {
    if (pkg === null || !canAssemble(pkg) || busy) {
      return;
    }
    // Assemble acts on the package shown, not on whatever the input now holds.
    setBusy(true);
    setErrors([]);
    await runAssembly(pkg.review_id);
    setBusy(false);
  }

  useEffect(() => {
    if (!openReviewId || openedFor.current === openReviewId) {
      return;
    }
    openedFor.current = openReviewId;
    setReviewId(openReviewId);
    void loadPackage(openReviewId, autoAssemble);
  }, [openReviewId, autoAssemble]);

  if (pkg && assessing) {
    return (
      <SectionAssessmentPage
        key={`${pkg.review_id}/${assessing}`}
        reviewId={pkg.review_id}
        platform={assessing}
        onBack={(error) => {
          setAssessing(null);
          // Reload, so the status and the section list are current (design/ass.md).
          void loadPackage(pkg.review_id).then(() => {
            if (error) {
              setErrors((current) => [...current, error]);
            }
          });
        }}
      />
    );
  }

  return (
    <>
      <Button
        variant="quiet"
        type="button"
        onClick={onBackToDashboard}
        disabled={busy}
      >
        Back to dashboard
      </Button>
      <h1>Review package</h1>
      <form className="review-id-form" onSubmit={load}>
        <Field label="Review ID">
          {(control) => (
            <TextInput
              {...control}
              value={reviewId}
              onChange={(e) => setReviewId(e.target.value)}
              autoComplete="off"
            />
          )}
        </Field>
        <Button
          variant="primary"
          type="submit"
          disabled={busy || reviewId.trim() === ""}
        >
          Load
        </Button>
      </form>

      {errors.map((e, i) => (
        <Alert tone="danger" announcement="assertive" title={e.message} key={i}>
          <small>{e.code}</small>
        </Alert>
      ))}

      {pkg && (
        // Keyed by review id, so another package starts on its first checklist tab.
        <PackageView
          key={pkg.review_id}
          pkg={pkg}
          busy={busy}
          onAssemble={() => void assemble()}
          onReload={() => void loadPackage(pkg.review_id)}
          onAssess={setAssessing}
        />
      )}
    </>
  );
}

function PackageView({
  pkg,
  busy,
  onAssemble,
  onReload,
  onAssess,
}: {
  pkg: ReviewPackage;
  busy: boolean;
  onAssemble: () => void;
  onReload: () => void;
  onAssess: (platform: Platform) => void;
}) {
  return (
    <section aria-label="Review package">
      <div className="workspace-panel">
        <dl className="facts">
          <dt>Review id</dt>
          <dd>{pkg.review_id}</dd>
          <dt>Status</dt>
          <dd>
            <Badge tone={reviewStatusTone(pkg.status)}>{pkg.status}</Badge>
          </dd>
          <dt>Jira Ticket</dt>
          <dd>{pkg.jira_ticket_key}</dd>
          {pkg.jira_ticket && (
            <>
              <dt>Ticket title</dt>
              <dd>{pkg.jira_ticket.title}</dd>
            </>
          )}
          <dt>Selected Platforms</dt>
          <dd>
            {pkg.selected_platforms.length > 0
              ? pkg.selected_platforms.join(", ")
              : "none"}
          </dd>
          <dt>SVN Branch</dt>
          <dd>{pkg.svn_branch ?? "none yet"}</dd>
          <dt>SVN evidence</dt>
          <dd>
            <EvidenceBadge evidence={pkg.svn_evidence} />
          </dd>
          <dt>Jenkins evidence</dt>
          <dd>
            <EvidenceBadge evidence={pkg.jenkins_evidence} />
          </dd>
          <dt>Review Record</dt>
          <dd>{pkg.review_record?.id ?? "none yet"}</dd>
        </dl>

        <div className="package-actions">
          <Button
            variant={canAssemble(pkg) ? "primary" : "secondary"}
            type="button"
            onClick={onAssemble}
            disabled={busy || !canAssemble(pkg)}
          >
            Assemble
          </Button>
        </div>
      </div>
      <ExportPanel pkg={pkg} busy={busy} onReload={onReload} />

      {pkg.missing.length > 0 && (
        <Alert
          tone="warning"
          announcement="assertive"
          title="These Changed Files have no Revision. Correct them in SVN, then assemble again:"
        >
          <ul>
            {pkg.missing.map((m) => (
              <li key={m.path}>
                <code>{m.path}</code>
              </li>
            ))}
          </ul>
        </Alert>
      )}

      <Diffs pkg={pkg} />
      <Builds pkg={pkg} />
      <Checklist pkg={pkg} />
      <Sections pkg={pkg} busy={busy} onAssess={onAssess} />
    </section>
  );
}

function EvidenceBadge({ evidence }: { evidence: Evidence }) {
  return (
    <Badge
      tone={
        evidence === "available"
          ? "success"
          : evidence === "unavailable"
            ? "danger"
            : "neutral"
      }
    >
      {evidenceLabel(evidence)}
    </Badge>
  );
}

function FileLine({ file }: { file: ChangedFile }) {
  const link = safeLink(file.repository_link);
  return (
    <li>
      <code>{file.path}</code>{" "}
      {file.revision === null ? (
        <span className="missing">no Revision</span>
      ) : (
        <>Revision {file.revision}</>
      )}{" "}
      {file.last_author !== null && <>by {file.last_author} </>}
      {link === null ? (
        <span>{file.repository_link}</span>
      ) : (
        <a href={link} target="_blank" rel="noreferrer noopener">
          repository link
        </a>
      )}
    </li>
  );
}

function Diffs({ pkg }: { pkg: ReviewPackage }) {
  const groups = groupDiffs(pkg.diffs);
  if (groups.length === 0) {
    return null;
  }
  return (
    <section className="workspace-panel">
      <h2>Diffs</h2>
      {groups.map((group) => (
        <section key={group.platform}>
          <h3>{group.platform}</h3>
          {group.diffs.map((d) => (
            <div className="diff" key={d.category}>
              <h4>{d.category}</h4>
              <ul>
                {d.changed_files.map((f) => (
                  <FileLine key={f.path} file={f} />
                ))}
              </ul>
              <details>
                <summary>
                  Diff ({group.platform}, {d.category})
                </summary>
                <pre>{d.diff}</pre>
              </details>
            </div>
          ))}
        </section>
      ))}
    </section>
  );
}

function Builds({ pkg }: { pkg: ReviewPackage }) {
  if (noMatchingBuild(pkg)) {
    return (
      <section className="workspace-panel">
        <h2>Jenkins Builds</h2>
        <Alert
          tone="warning"
          title="No matching Jenkins Build for this SVN Branch."
        />
      </section>
    );
  }
  if (pkg.jenkins_builds.length === 0) {
    return null;
  }
  return (
    <section className="workspace-panel">
      <h2>Jenkins Builds</h2>
      <div className="grid-scroll">
        <table>
          <thead>
            <tr>
              <th>Build</th>
              <th>Name</th>
              <th>Result</th>
              <th>Built at</th>
              <th>Preselected</th>
            </tr>
          </thead>
          <tbody>
            {pkg.jenkins_builds.map((b) => {
              const preselected = b.build_number === pkg.preselected_build;
              return (
                <tr
                  key={b.build_number}
                  className={preselected ? "preselected" : undefined}
                >
                  <td>{b.build_number}</td>
                  <td>{b.name}</td>
                  <td>{b.result}</td>
                  <td>{formatBuildTime(b.built_at)}</td>
                  <td>{preselected ? "Preselected" : ""}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Checklist({ pkg }: { pkg: ReviewPackage }) {
  const tabs = pkg.review_checklist?.tabs ?? [];
  const [chosen, setChosen] = useState(0);
  if (tabs.length === 0) {
    return null;
  }
  const current = Math.min(chosen, tabs.length - 1);
  const tab = tabs[current];
  return (
    <section className="workspace-panel">
      <h2>Review Checklist</h2>
      <div
        className="checklist-tabs"
        role="tablist"
        aria-label="Review Checklist Platforms"
      >
        {tabs.map((t, i) => (
          <Button
            key={t.platform}
            type="button"
            role="tab"
            id={`checklist-tab-${t.platform}`}
            aria-selected={i === current}
            aria-controls="checklist-panel"
            tabIndex={i === current ? 0 : -1}
            variant={i === current ? "secondary" : "quiet"}
            onClick={() => setChosen(i)}
            onKeyDown={(event) => {
              const next = {
                ArrowRight: (i + 1) % tabs.length,
                ArrowLeft: (i - 1 + tabs.length) % tabs.length,
                Home: 0,
                End: tabs.length - 1,
              }[event.key];
              if (typeof next !== "number") return;
              event.preventDefault();
              setChosen(next);
              const buttons =
                event.currentTarget.parentElement?.querySelectorAll("button");
              buttons?.[next]?.focus();
            }}
          >
            {t.platform}
          </Button>
        ))}
      </div>
      <div
        role="tabpanel"
        id="checklist-panel"
        tabIndex={0}
        aria-labelledby={`checklist-tab-${tab.platform}`}
      >
        <ul>
          {tab.changed_files.map((path) => (
            <li key={path}>
              <code>{path}</code>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

/**
 * The Review Sections with each Reviewer's progress, and Assess per section
 * (UC-ASS-assess-review-section, step 1; design/ass.md).
 */
function Sections({
  pkg,
  busy,
  onAssess,
}: {
  pkg: ReviewPackage;
  busy: boolean;
  onAssess: (platform: Platform) => void;
}) {
  const [sections, setSections] = useState<ReviewSections | null>(null);
  const [error, setError] = useState<ShownError | null>(null);
  const hasChecklist = (pkg.review_checklist?.tabs.length ?? 0) > 0;

  // Every load of the package (a new `pkg`) reads the list again, so progress is
  // current; a reply for an earlier load is dropped, and no earlier error stays.
  useEffect(() => {
    setSections(null);
    setError(null);
    if ((pkg.review_checklist?.tabs.length ?? 0) === 0) {
      return;
    }
    let current = true;
    void listReviewSections(pkg.review_id).then((result) => {
      if (!current) {
        return;
      }
      if (result.ok) {
        setSections(result.data);
      } else {
        setError({
          message: messageFor(result.error, assessmentMessages(pkg.review_id)),
          code: result.error.code,
        });
      }
    });
    return () => {
      current = false;
    };
  }, [pkg]);

  if (!hasChecklist) {
    return null;
  }
  return (
    <section className="workspace-panel">
      <h2>Review Sections</h2>
      {error && (
        <Alert tone="danger" announcement="assertive" title={error.message}>
          <small>{error.code}</small>
        </Alert>
      )}
      {sections && (
        <>
          {sections.needs_follow_up && (
            <Alert tone="warning" title="This review needs follow-up." />
          )}
          <ul className="section-list">
            {sections.sections.map((s) => (
              <li key={s.platform}>
                <strong>{s.platform}</strong>:{" "}
                {s.assessments.length === 0
                  ? "unassessed"
                  : s.assessments
                      .map(
                        (a) =>
                          `${a.reviewer_identity} ${progressLabel(a)}${isResolved(a.state) ? "" : " (unresolved)"}`,
                      )
                      .join("; ")}{" "}
                <Button
                  type="button"
                  disabled={busy}
                  onClick={() => onAssess(s.platform)}
                >
                  Assess
                </Button>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

export default ReviewPackagePage;
