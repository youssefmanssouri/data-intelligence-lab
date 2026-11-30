"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import {
  display,
  clipText,
  errorMessage,
  getDataset,
  getInsights,
  sourceName,
  STAT_FIELDS,
  type Column,
  type Dataset,
  type Insights,
  type Numeric,
} from "@/services/api";
import { insightsMarkdown, reportFileName } from "@/services/report";
import s from "./workspace.module.css";

// Backend threshold for the high-missingness warning (core/profiling.py).
const HIGH_MISSING = 0.5;
// Presentation only: a 0–1 ratio as a bounded number for bar widths and labels.
function ratio(value: Numeric): number {
  const n = Number(value.value);
  return Number.isFinite(n) ? Math.min(1, Math.max(0, n)) : 0;
}
function percent(value: Numeric): number {
  return ratio(value) * 100;
}
function score(value: Numeric): number {
  const n = Number(value.value);
  return Number.isFinite(n) ? Math.min(100, Math.max(0, n)) : 0;
}

export function MetadataLoading() {
  return (
    <div role="status" className={s.loading}>
      <p className={s.eyebrow}>Dataset profile</p>
      <h1>Retrieving your profile.</h1>
      <p>Reading stored metadata from the local backend.</p>
      <progress aria-label="Loading dataset metadata" />
    </div>
  );
}

function ColumnProfile({ column: c }: { column: Column }) {
  const [expanded, setExpanded] = useState(false);
  const hasStats = Object.keys(c.stats).length > 0;
  return (
    <details
      className={s.column}
      onToggle={(event) => setExpanded(event.currentTarget.open)}
    >
      <summary>
        <span className={s.columnName}>{clipText(c.name)}</span>
        <span className={s.badge} data-type={c.inferred_type}>
          {c.inferred_type}
        </span>
        <span className={s.missingCell}>
          <span className={s.bar} aria-hidden="true">
            <span
              className={
                ratio(c.null_ratio) >= HIGH_MISSING ? s.high : undefined
              }
              style={{ width: `${percent(c.null_ratio)}%` }}
            />
          </span>
          <span className={s.columnHint}>{display(c.null_count)} missing</span>
        </span>
        <span className={s.distinct}>{display(c.distinct_count)} distinct</span>
        <span className={s.plus} aria-hidden="true">
          +
        </span>
      </summary>
      {expanded ? (
        <div className={s.columnBody}>
          <dl className={s.stats}>
            <div>
              <dt>Total values</dt>
              <dd>{display(c.total_count)}</dd>
            </div>
            <div>
              <dt>Missing values</dt>
              <dd>{display(c.null_count)}</dd>
            </div>
            <div>
              <dt>Missing ratio (0–1)</dt>
              <dd>{display(c.null_ratio)}</dd>
            </div>
            <div>
              <dt>Distinct non-null values</dt>
              <dd>{display(c.distinct_count)}</dd>
            </div>
            <div>
              <dt>All values unique & non-null</dt>
              <dd>{display(c.is_unique)}</dd>
            </div>
          </dl>
          {hasStats ? (
            <dl className={s.stats}>
              {STAT_FIELDS[c.inferred_type].map(([key, label]) => (
                <div key={key}>
                  <dt>{label}</dt>
                  <dd>
                    {typeof c.stats[key] === "string"
                      ? clipText(c.stats[key])
                      : display(c.stats[key])}
                  </dd>
                </div>
              ))}
            </dl>
          ) : (
            <p className={s.quiet}>
              {c.total_count.value === "0"
                ? "No observations. This dataset contains a header row only."
                : c.null_count.value === c.total_count.value
                  ? "All values are missing. No type-specific statistics are available."
                  : "No type-specific statistics are available for this column."}
            </p>
          )}
          <p className={s.inference}>
            Inference reason: {clipText(c.inference_reason)} · Policy version{" "}
            {clipText(c.inference_policy_version)}. Uniqueness describes
            observed values and does not classify an identifier.
          </p>
        </div>
      ) : null}
    </details>
  );
}

const COLUMNS_PER_PAGE = 25;
function ColumnProfiles({ columns }: { columns: Column[] }) {
  const [page, setPage] = useState(0);
  const heading = useRef<HTMLHeadingElement>(null);
  const current = Math.min(
    page,
    Math.max(0, Math.ceil(columns.length / COLUMNS_PER_PAGE) - 1),
  );
  const first = current * COLUMNS_PER_PAGE;
  function move(next: number) {
    setPage(next);
    heading.current?.focus();
  }
  return (
    <section className={s.card} aria-labelledby="columns-title">
      <div className={s.cardHead}>
        <h2 id="columns-title" ref={heading} tabIndex={-1}>
          Column profiles
        </h2>
        <p>Expand a column to inspect its statistics</p>
      </div>
      <p className={`${s.quiet} ${s.columnsNote}`}>
        Long text is shortened for display. Numeric statistics are shown without
        truncation.
      </p>
      {columns.length ? (
        <>
          <div className={s.tableHead} aria-hidden="true">
            <span>Column</span>
            <span>Type</span>
            <span>Missing</span>
            <span>Distinct</span>
            <span />
          </div>
          <div className={s.columns}>
            {columns
              .slice(first, first + COLUMNS_PER_PAGE)
              .map((column, index) => (
                <ColumnProfile
                  key={`${first + index}-${column.name}`}
                  column={column}
                />
              ))}
          </div>
          {columns.length > COLUMNS_PER_PAGE ? (
            <nav aria-label="Column profile pages" className={s.errorActions}>
              <button
                className={s.secondary}
                disabled={current === 0}
                onClick={() => move(current - 1)}
              >
                Previous columns
              </button>
              <p role="status">
                Columns {first + 1}–
                {Math.min(first + COLUMNS_PER_PAGE, columns.length)} of{" "}
                {columns.length}
              </p>
              <button
                className={s.secondary}
                disabled={first + COLUMNS_PER_PAGE >= columns.length}
                onClick={() => move(current + 1)}
              >
                Next columns
              </button>
            </nav>
          ) : null}
        </>
      ) : (
        <p className={s.quiet}>No column profiles were returned.</p>
      )}
    </section>
  );
}

const CHART_LIMIT = 10;
function MissingChart({ dataset: d }: { dataset: Dataset }) {
  // Sort a copy by missing ratio; the source column order is never changed.
  const missing = d.columns
    .map((column, index) => ({ column, index, r: ratio(column.null_ratio) }))
    .filter((item) => item.r > 0)
    .sort((a, b) => b.r - a.r || a.index - b.index);
  const shown = missing.slice(0, CHART_LIMIT);
  return (
    <section className={s.card} aria-labelledby="missing-title">
      <div className={s.cardHead}>
        <h2 id="missing-title">Missing values by column</h2>
        <p>
          {missing.length > CHART_LIMIT
            ? `Top ${CHART_LIMIT} of ${missing.length} columns`
            : `${missing.length} of ${d.columns.length} columns`}
        </p>
      </div>
      <p className={s.chartSub}>
        Total missing: <b>{display(d.quality.total_missing_cells)}</b> of{" "}
        {display(d.quality.total_cells)} cells
      </p>
      {shown.length ? (
        <div className={s.chart}>
          {shown.map(({ column, index, r }) => (
            <div className={s.chartRow} key={`${index}-${column.name}`}>
              <span className={s.chartName} title={clipText(column.name)}>
                {clipText(column.name, 60)}
              </span>
              <span className={s.chartTrack} aria-hidden="true">
                <span
                  className={r >= HIGH_MISSING ? s.high : undefined}
                  style={{ width: `${r * 100}%` }}
                />
              </span>
              <span className={s.chartValue}>
                {(r * 100).toFixed(1)}%
                <small>{display(column.null_count)}</small>
              </span>
            </div>
          ))}
        </div>
      ) : (
        <p className={s.quiet}>No column has missing values.</p>
      )}
      <p className={s.chartNote}>
        Percentages are rounded for display. Columns at 50% or more are
        highlighted, matching the backend&rsquo;s high-missingness warning.
      </p>
    </section>
  );
}

const SEVERITY_LABEL = {
  high: "Important",
  medium: "Worth checking",
  info: "Good to know",
} as const;
const INSIGHT_LIMIT = 8;

function downloadText(fileName: string, text: string) {
  const url = URL.createObjectURL(
    new Blob([text], { type: "text/markdown;charset=utf-8" }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  document.body.appendChild(link);
  link.click();
  link.remove();
  // Revoke after the click has been handled; the file is generated in memory only.
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

function InsightsPanel({
  datasetId,
  revision,
  fileName,
  rowCount,
}: {
  datasetId: string;
  revision: number;
  fileName: string;
  rowCount: string;
}) {
  const [state, setState] = useState<{ data?: Insights; error?: string }>({});
  const [expanded, setExpanded] = useState(false);
  const [open, setOpen] = useState<ReadonlySet<number>>(new Set());
  const toggle = (index: number) =>
    setOpen((current) => {
      const next = new Set(current);
      if (next.has(index)) next.delete(index);
      else next.add(index);
      return next;
    });
  useEffect(() => {
    const controller = new AbortController();
    getInsights(datasetId, controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setState({ data });
      },
      (error) => {
        if (!controller.signal.aborted)
          setState({ error: errorMessage(error) });
      },
    );
    return () => controller.abort();
  }, [datasetId, revision]);
  const d = state.data;
  const items = d ? (expanded ? d.items : d.items.slice(0, INSIGHT_LIMIT)) : [];
  return (
    <section
      className={`${s.card} ${s.insights}`}
      aria-labelledby="insights-title"
      aria-busy={!d && !state.error}
    >
      <div className={s.cardHead}>
        <h2 id="insights-title">What this data says</h2>
        <p>Rule-based · same data, same results</p>
      </div>
      {state.error ? (
        <p className={s.quiet} aria-live="polite">
          Insights are unavailable right now. The profile below is unaffected.{" "}
          {state.error}
        </p>
      ) : !d ? (
        <p className={s.quiet} aria-live="polite">
          Reading the data…
        </p>
      ) : d.items.length === 0 ? (
        <p className={s.quiet}>
          No notable patterns were found by the built-in rules. This does not
          mean the data is correct for your purpose.
        </p>
      ) : (
        <>
          <ul id="insights-list" className={s.insightList}>
            {items.map((item, index) => (
              <li
                key={`${item.code}-${item.columns.join("|")}-${index}`}
                data-severity={item.severity}
              >
                <span className={s.severity}>
                  {SEVERITY_LABEL[item.severity]}
                </span>
                <div>
                  <p className={s.insightTitle}>{clipText(item.title, 400)}</p>
                  <p className={s.insightDetail}>
                    {clipText(item.detail, 600)}
                  </p>
                  {item.evidence.length ? (
                    <>
                      <button
                        type="button"
                        className={s.evidenceToggle}
                        aria-expanded={open.has(index)}
                        aria-controls={`insight-evidence-${index}`}
                        onClick={() => toggle(index)}
                      >
                        {open.has(index)
                          ? "Hide the numbers"
                          : "Show the numbers"}
                      </button>
                      {open.has(index) ? (
                        <dl
                          id={`insight-evidence-${index}`}
                          className={s.evidence}
                        >
                          {item.evidence.map((row) => (
                            <div key={row.key}>
                              <dt>{row.label}</dt>
                              <dd>{row.value}</dd>
                            </div>
                          ))}
                          <div>
                            <dt>Rule</dt>
                            <dd>{clipText(item.code, 60)}</dd>
                          </div>
                        </dl>
                      ) : null}
                    </>
                  ) : null}
                </div>
              </li>
            ))}
          </ul>
          {d.items.length > INSIGHT_LIMIT ? (
            <button
              className={s.secondary}
              aria-controls="insights-list"
              aria-expanded={expanded}
              onClick={() => setExpanded((value) => !value)}
            >
              {expanded
                ? "Show fewer insights"
                : `Show all ${d.items.length} insights`}
            </button>
          ) : null}
        </>
      )}
      {d ? (
        <div className={s.insightActions}>
          <button
            type="button"
            className={s.secondary}
            onClick={() =>
              downloadText(
                reportFileName(fileName),
                insightsMarkdown(d, { datasetId, fileName, rowCount }),
              )
            }
          >
            Export as Markdown
          </button>
          <span className={s.quiet}>
            All {d.items.length} {d.items.length === 1 ? "finding" : "findings"}{" "}
            with their numbers, saved as a file on this PC.
          </span>
        </div>
      ) : null}
      {d ? (
        <p className={s.chartNote}>
          {d.sampled
            ? `Value-based findings use ${display(d.rows_examined)} evenly spaced rows. `
            : ""}
          {d.partial
            ? "Some checks were skipped to stay within the time limit. "
            : ""}
          {d.truncated ? "Only the most important findings are listed. " : ""}
          Findings describe patterns in this file; relationships are not causes.
          Computed on this PC with rule set {clipText(d.method_version, 20)}.
        </p>
      ) : null}
    </section>
  );
}

function Profile({
  dataset: d,
  refresh,
  refreshing,
  revision,
}: {
  dataset: Dataset;
  refresh: () => void;
  refreshing: boolean;
  revision: number;
}) {
  const [warningLimit, setWarningLimit] = useState(20);
  const warnings = [...new Set([...d.quality.warnings, ...d.warnings])];
  const breakdown = [
    {
      label: "Completeness",
      score: d.quality.completeness_score,
      note: "60% weight · Proportion of populated cells.",
    },
    {
      label: "Row uniqueness",
      score: d.quality.uniqueness_score,
      note: "30% weight · Proportion of distinct raw rows.",
    },
    {
      label: "Column variation",
      score: d.quality.validity_score,
      note: "10% weight · The backend “validity” score penalises constant columns.",
    },
  ];
  const c = score(d.quality.completeness_score) * 0.6;
  const u = score(d.quality.uniqueness_score) * 0.3;
  const v = score(d.quality.validity_score) * 0.1;
  const ring = `conic-gradient(var(--lime) 0 ${c}%, var(--lime-2) ${c}% ${c + u}%, var(--lime-3) ${c + u}% ${c + u + v}%, var(--track) ${c + u + v}% 100%)`;
  return (
    <>
      <div className={s.pageHead}>
        <div>
          <div className={s.titleRow}>
            <h1>Data Health Dashboard</h1>
            <span className={s.chip}>{clipText(sourceName(d.filename))}</span>
          </div>
          <div className={s.meta}>
            <span>Dataset {d.dataset_id}</span>
            <span>Uploaded {clipText(d.created_at ?? "Not available")}</span>
          </div>
        </div>
        <div className={s.actions}>
          <button
            className={s.secondary}
            disabled={refreshing}
            onClick={refresh}
          >
            {refreshing ? "Refreshing…" : "Refresh metadata"}
          </button>
          <Link className={s.primary} href="/">
            + Import another dataset
          </Link>
        </div>
      </div>
      <section id="overview" aria-label="Dataset health summary">
        <dl className={s.kpis}>
          <div className={s.fact}>
            <dt>Rows</dt>
            <dd>{display(d.row_count)}</dd>
          </div>
          <div className={s.fact}>
            <dt>Columns</dt>
            <dd>{display(d.column_count)}</dd>
          </div>
          <div className={s.fact}>
            <dt>Total cells</dt>
            <dd>{display(d.quality.total_cells)}</dd>
          </div>
          <div className={s.fact}>
            <dt>Missing cells</dt>
            <dd>{display(d.quality.total_missing_cells)}</dd>
          </div>
          <div className={s.fact}>
            <dt>Duplicate rows</dt>
            <dd>{display(d.quality.duplicate_row_count)}</dd>
          </div>
        </dl>
      </section>
      {d.row_count.value === "0" ? (
        <div className={`${s.card} ${s.empty}`}>
          <h2>A structure without observations.</h2>
          <p>
            This CSV contains a header row only. The backend assigns a score of
            100 to an empty dataset; it is not evidence of data quality. Add
            observations to obtain meaningful profiles.
          </p>
        </div>
      ) : (
        <InsightsPanel
          datasetId={d.dataset_id}
          revision={revision}
          fileName={sourceName(d.filename)}
          rowCount={display(d.row_count)}
        />
      )}
      <div className={s.dashGrid}>
        <div className={s.stack}>
          <MissingChart dataset={d} />
          <ColumnProfiles columns={d.columns} />
        </div>
        <div className={s.stack}>
          <section className={s.card} aria-labelledby="quality-title">
            <div className={s.cardHead}>
              <h2 id="quality-title">Data health score</h2>
              <p>Backend metrics · no additional scoring</p>
            </div>
            <div className={s.scoreTop}>
              <div className={s.ring} style={{ background: ring }}>
                <p className={s.healthValue}>
                  {display(d.quality.overall_score)} <span>/ 100</span>
                </p>
              </div>
              <div className={s.legend} aria-hidden="true">
                <span>
                  <i style={{ background: "var(--lime)" }} />
                  Completeness · 60%
                </span>
                <span>
                  <i style={{ background: "var(--lime-2)" }} />
                  Uniqueness · 30%
                </span>
                <span>
                  <i style={{ background: "var(--lime-3)" }} />
                  Variation · 10%
                </span>
              </div>
            </div>
            <p className={s.healthNote}>
              A structural quality measure of completeness, row uniqueness, and
              column variation. It does not measure semantic validity or fitness
              for your analysis.
            </p>
            <div className={s.breakdown}>
              {breakdown.map((item) => (
                <div key={item.label}>
                  <p className={s.scoreTitle}>
                    {item.label}
                    <span>{display(item.score)} / 100</span>
                  </p>
                  <span className={s.bar} aria-hidden="true">
                    <span style={{ width: `${score(item.score)}%` }} />
                  </span>
                  <p className={s.scoreText}>{item.note}</p>
                </div>
              ))}
            </div>
          </section>
          <section className={s.card} aria-labelledby="warnings-title">
            <div className={s.cardHead}>
              <h2 id="warnings-title">Quality notes</h2>
              <p>
                {warnings.length} {warnings.length === 1 ? "note" : "notes"}
              </p>
            </div>
            {warnings.length ? (
              <>
                <ul id="quality-notes-list" className={s.warnings}>
                  {warnings.slice(0, warningLimit).map((warning) => (
                    <li key={warning}>{clipText(warning, 400)}</li>
                  ))}
                </ul>
                {warnings.length > 20 ? (
                  <div className={s.errorActions}>
                    <p role="status">
                      Showing {Math.min(warningLimit, warnings.length)} of{" "}
                      {warnings.length} notes.
                    </p>
                    {warningLimit < warnings.length ? (
                      <button
                        className={s.secondary}
                        aria-controls="quality-notes-list"
                        onClick={() => setWarningLimit((limit) => limit + 20)}
                      >
                        Show more notes
                      </button>
                    ) : null}
                    {warningLimit > 20 ? (
                      <button
                        className={s.secondary}
                        aria-controls="quality-notes-list"
                        onClick={() => setWarningLimit(20)}
                      >
                        Show less notes
                      </button>
                    ) : null}
                  </div>
                ) : null}
              </>
            ) : (
              <p className={s.quiet}>
                No quality warnings were reported by the backend. This does not
                establish semantic correctness.
              </p>
            )}
          </section>
          <section className={s.card} aria-labelledby="source-title">
            <div className={s.cardHead}>
              <h2 id="source-title">Import details</h2>
              <p>Stored dataset metadata</p>
            </div>
            <dl className={s.details}>
              <div>
                <dt>Encoding</dt>
                <dd>{clipText(d.encoding)}</dd>
              </div>
              <div>
                <dt>Delimiter</dt>
                <dd>
                  {d.delimiter === "\t"
                    ? "Tab"
                    : d.delimiter === ","
                      ? "Comma"
                      : d.delimiter === ";"
                        ? "Semicolon"
                        : clipText(d.delimiter)}
                </dd>
              </div>
              <div>
                <dt>Total cells</dt>
                <dd>{display(d.quality.total_cells)}</dd>
              </div>
              <div>
                <dt>Source file</dt>
                <dd>{clipText(sourceName(d.filename))}</dd>
              </div>
            </dl>
          </section>
        </div>
      </div>
    </>
  );
}

export default function Dashboard({ datasetId }: { datasetId: string }) {
  const [state, setState] = useState<{
    data?: Dataset;
    error?: string;
    busy: boolean;
  }>({ busy: true });
  const [revision, setRevision] = useState(0);
  const errorRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const controller = new AbortController();
    getDataset(datasetId, controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setState({ data, busy: false });
      },
      (error) => {
        if (!controller.signal.aborted)
          setState({ error: errorMessage(error), busy: false });
      },
    );
    return () => controller.abort();
  }, [datasetId, revision]);
  useEffect(() => {
    if (state.error) errorRef.current?.focus();
  }, [state.error]);
  if (state.error)
    return (
      <div className={s.errorPage}>
        <p className={s.eyebrow}>Dataset unavailable</p>
        <h1>Let’s get you back to your data.</h1>
        <div className={s.error} role="alert" tabIndex={-1} ref={errorRef}>
          {state.error}
        </div>
        <div className={s.errorActions}>
          <button
            className={s.primary}
            onClick={() => {
              setState({ busy: true });
              setRevision((value) => value + 1);
            }}
          >
            Try again
          </button>
          <Link href="/" className={s.secondary}>
            Upload a CSV
          </Link>
        </div>
      </div>
    );
  if (!state.data) return <MetadataLoading />;
  return (
    <div aria-busy={state.busy}>
      <Profile
        dataset={state.data}
        refreshing={state.busy}
        revision={revision}
        refresh={() => {
          if (state.busy) return;
          setState((current) => ({ ...current, busy: true }));
          setRevision((value) => value + 1);
        }}
      />
      {state.busy ? (
        <p role="status" className={s.status}>
          Retrieving the latest metadata…
        </p>
      ) : null}
    </div>
  );
}
