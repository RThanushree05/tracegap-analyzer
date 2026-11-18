import { el, icon } from "../dom.js";
import { formatDate, formatNumber, plural } from "../format.js";
import { matchedRatio, location, routeLabel } from "../model.js";
import { findingCard } from "./findings.js";
import { noScanState } from "./overview.js";
import { button, notice, table } from "./parts.js";

/** Printable report: use the browser's Print dialog to print or save as PDF. */
export function reportView({ scan, navigate }) {
  if (!scan) return noScanState(navigate);

  const s = scan.stats;
  const ratio = matchedRatio(scan);

  return el(
    "div",
    { class: "view report" },
    el(
      "div",
      { class: "report__toolbar no-print" },
      button("Back to overview", { onClick: () => navigate("#/overview") }),
      button("Print or save as PDF", { variant: "primary", icon: icon("print", 16), onClick: () => window.print() }),
    ),

    el(
      "header",
      { class: "report__head" },
      el("p", { class: "report__brand" }, "TraceGap · Application Implementation Integrity Analyzer"),
      el("h1", null, scan.projectName),
      el("p", { class: "muted" }, `Scanned ${formatDate(scan.scannedAt)}${scan.engineVersion ? ` · analyzer ${scan.engineVersion}` : ""}`),
    ),

    el(
      "dl",
      { class: "metrics metrics--report" },
      ...[
        ["Files scanned", s.filesScanned],
        ["Source files", s.sourceFiles],
        ["Source lines", s.totalLines],
        ["Frontend API calls", s.calls],
        ["Backend routes", s.routes],
        ["Matched", s.matched],
        ["Findings", s.findings],
      ].map(([label, value]) => el("div", { class: "metric" }, el("dt", null, label), el("dd", null, formatNumber(value)))),
    ),

    ratio === null
      ? el("p", null, "No supported relationships evaluated.")
      : el("p", null, `Supported relationships matched: ${formatNumber(s.matched)} of ${formatNumber(s.matched + s.mismatched)} (${Math.round(ratio * 100)}%).`),

    el("h2", null, "Findings"),
    s.findings === 0
      ? s.matched + s.mismatched === 0
        ? notice("info", "No findings, but nothing was evaluated.", "No supported frontend-to-backend relationships were found, so this report says nothing about API consistency.")
        : notice("ok", "No gaps were detected by the currently supported checks.", "This is not proof that the complete application is defect-free.")
      : el("div", { class: "stack" }, ...scan.findings.map(findingCard)),

    el("h2", null, `Frontend calls (${plural(scan.calls.length, "call")})`),
    scan.calls.length
      ? table(["Method", "Path", "Location"], scan.calls.map((c) => [c.method, c.path, location(c)]))
      : el("p", { class: "muted" }, "None found."),

    el("h2", null, `Backend routes (${plural(scan.routes.length, "route")})`),
    scan.routes.length
      ? table(["Route", "Location"], scan.routes.map((r) => [routeLabel(r), location(r)]))
      : el("p", { class: "muted" }, "None found."),

    el("h2", null, "Limits of this report"),
    el(
      "p",
      null,
      "Static analysis only: uploaded code was read, never executed. A verified mismatch is verified within the currently supported extraction and comparison rules. This report does not establish runtime, database, business-logic or security correctness.",
    ),
  );
}
