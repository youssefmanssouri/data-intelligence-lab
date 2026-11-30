import { validDatasetId, type Insights, type Severity } from "./api";

/** Details printed at the top of an exported report. */
export type ReportSource = {
  datasetId: string;
  fileName: string;
  rowCount: string;
};

const SECTIONS: ReadonlyArray<readonly [Severity, string]> = [
  ["high", "Important"],
  ["medium", "Worth checking"],
  ["info", "Good to know"],
];

/**
 * Escapes text from the dataset (column names, cell values) so a Markdown viewer
 * shows it literally: no links, images, emphasis, HTML or broken table cells.
 */
export function escapeMarkdown(text: string): string {
  return (
    text
      .replace(/[\r\n]+/g, " ")
      .replace(/[\\`*[\]|<>~&]/g, (c) => `\\${c}`)
      // An underscore between letters or digits (order_date) never starts emphasis;
      // only escape the ones at a word boundary (_x_).
      .replace(/(?<![A-Za-z0-9])_|_(?![A-Za-z0-9])/g, "\\_")
  );
}

/** A file name derived from the dataset's source file: letters, digits, - and _ only. */
export function reportFileName(fileName: string): string {
  const base = fileName.replace(/\.[^.]*$/, "");
  const safe = base
    .replace(/[^A-Za-z0-9_-]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 60);
  return `insights-${safe || "dataset"}.md`;
}

/**
 * Renders the findings as Markdown. Deterministic: the same insights and source
 * always give the same text (no clock, no locale beyond what the API already formatted).
 */
export function insightsMarkdown(d: Insights, source: ReportSource): string {
  const lines: string[] = [
    `# What this data says: ${escapeMarkdown(source.fileName)}`,
    "",
    // Dataset ids are validated as [A-Za-z0-9_-] and need no escaping.
    `- Dataset: ${validDatasetId(source.datasetId) ? source.datasetId : "unknown"}`,
    `- Rows: ${/^\d+$/.test(source.rowCount) ? source.rowCount : "unknown"}`,
    `- Rule set: ${escapeMarkdown(d.method_version)} (rule-based and deterministic; computed locally by Data Intelligence Lab)`,
  ];
  if (d.sampled)
    lines.push(
      `- Value-based findings use ${escapeMarkdown(d.rows_examined.value)} evenly spaced rows.`,
    );
  if (d.partial)
    lines.push("- Some checks were skipped to stay within the time limit.");
  if (d.truncated) lines.push("- Only the most important findings are listed.");
  lines.push(
    "",
    "Findings describe patterns in this file. Relationships between columns are not proof of a cause.",
  );
  if (d.items.length === 0) {
    lines.push(
      "",
      "No notable patterns were found by the built-in rules. This does not mean the data is correct for your purpose.",
    );
  }
  let number = 0;
  for (const [severity, heading] of SECTIONS) {
    const items = d.items.filter((item) => item.severity === severity);
    if (!items.length) continue;
    lines.push("", `## ${heading}`);
    for (const item of items) {
      number += 1;
      lines.push(
        "",
        `### ${number}. ${escapeMarkdown(item.title)}`,
        "",
        escapeMarkdown(item.detail),
      );
      if (item.evidence.length) {
        lines.push("", "| Evidence | Value |", "| --- | --- |");
        for (const row of item.evidence)
          lines.push(
            `| ${escapeMarkdown(row.label)} | ${escapeMarkdown(row.value)} |`,
          );
      }
      lines.push(
        "",
        /^[A-Z0-9_]+$/.test(item.code)
          ? `Rule: \`${item.code}\``
          : `Rule: ${escapeMarkdown(item.code)}`,
      );
    }
  }
  return lines.join("\n") + "\n";
}
