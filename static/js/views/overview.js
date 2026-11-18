import { COVERAGE } from "../config.js";
import { el, icon, wire } from "../dom.js";
import { downloadJson } from "../export.js";
import { formatDate, formatDuration, formatNumber, plural } from "../format.js";
import { matchedRatio } from "../model.js";
import { button, chip, emptyState, notice, pageHeader } from "./parts.js";

const COVERAGE_LABEL = { active: "Active", experimental: "Experimental", planned: "Planned" };
const COVERAGE_TONE = { active: "ok", experimental: "warn", planned: "neutral" };
const PALETTE = ["var(--c1)", "var(--c2)", "var(--c3)", "var(--c4)", "var(--c5)", "var(--c6)"];

export function noScanState(navigate) {
  return emptyState(
    "No scan yet",
    "Run an analysis first. Overview, Findings and Evidence show the result of the most recent scan.",
    button("New Scan", { variant: "primary", onClick: () => navigate("#/scan") }),
  );
}

function metric(label, value, { alert = false } = {}) {
  return el(
    "div",
    { class: `metric${alert ? " metric--alert" : ""}` },
    el("dt", null, label),
    el("dd", null, formatNumber(value)),
  );
}

function resolutionNode(kind, value, caption) {
  return el(
    "div",
    { class: "flow-node" },
    el("span", { class: "flow-node__label" }, kind),
    el("span", { class: "flow-node__value" }, formatNumber(value)),
    caption ? el("span", { class: "flow-node__caption" }, caption) : null,
  );
}

export function overviewView({ scan, navigate }) {
  if (!scan) return noScanState(navigate);

  const s = scan.stats;
  const ratio = matchedRatio(scan);
  const skipped = Object.entries(scan.ignored);
  const supportedFiles = [".js", ".jsx", ".ts", ".tsx"].reduce((n, ext) => n + (scan.raw.extensions?.[ext] ?? 0), 0);

  const languages = Object.entries(scan.languages).sort((a, b) => b[1] - a[1]);
  const languageTotal = languages.reduce((n, [, count]) => n + count, 0);

  const meta = [
    `Scanned ${formatDate(scan.scannedAt)}`,
    scan.analysisMs != null ? `analysis ${formatDuration(scan.analysisMs)}` : `request ${formatDuration(scan.elapsedMs)}`,
    scan.engineVersion ? `analyzer ${scan.engineVersion}` : null,
  ]
    .filter(Boolean)
    .join(" · ");

  return el(
    "div",
    { class: "view" },
    pageHeader(
      scan.projectName,
      meta,
      button("Download JSON Report", { icon: icon("download", 16), onClick: () => downloadJson(scan) }),
      button("Print report", { icon: icon("print", 16), onClick: () => navigate("#/report") }),
    ),

    supportedFiles === 0
      ? notice(
          "warn",
          "No supported source files were found.",
          "TraceGap reads .js, .jsx, .ts and .tsx files, and this ZIP contains none, so there was nothing to analyze. Check that the ZIP holds the project's source folders.",
        )
      : s.calls === 0 && s.routes === 0
        ? notice(
            "warn",
            "No supported frontend calls or backend routes were found.",
            "TraceGap reads axios and fetch calls and Express app.* / router.* routes in .js, .jsx, .ts and .tsx files. A project that uses another HTTP client, framework or language reports zero here. That is a limit of the current analyzer, not a verdict on the project.",
          )
        : s.calls === 0
          ? notice("info", "No frontend API calls were found.", "Nothing was available to compare against the backend routes.")
          : s.routes === 0
            ? notice("info", "No backend routes were found.", "Every frontend call is reported as unmatched because no supported Express route was discovered.")
            : null,

    skipped.length
      ? notice(
          "info",
          "Dependency and build folders were skipped.",
          skipped.map(([name, n]) => `${name} (${plural(n, "file")})`).join(", "),
          ". Only the project's own source is analyzed.",
        )
      : null,

    el(
      "dl",
      { class: "metrics", "aria-label": "Scan summary" },
      metric("Files Scanned", s.filesScanned),
      metric("Source Files", s.sourceFiles),
      metric("Source Lines", s.totalLines),
      metric("Frontend API Calls", s.calls),
      metric("Backend Routes", s.routes),
      metric("Matched Relationships", s.matched),
      metric("Findings", s.findings, { alert: s.findings > 0 }),
    ),

    el(
      "div",
      { class: "overview-grid" },

      el(
        "section",
        { class: "panel panel--pad span-2", "aria-labelledby": "rel-title" },
        el("h2", { id: "rel-title" }, "Relationship summary"),
        el(
          "div",
          { class: "flow" },
          resolutionNode("Frontend API Calls", s.calls),
          wire(s.calls > 0 ? "ok" : "ghost"),
          el(
            "div",
            { class: "flow-node flow-node--mid" },
            el("span", { class: "flow-node__label" }, "Relationship Resolution"),
            el(
              "span",
              { class: "resolution" },
              el("span", { class: "resolution__row resolution__row--ok" }, el("b", null, formatNumber(s.matched)), " matched"),
              el("span", { class: `resolution__row${s.mismatched > 0 ? " resolution__row--bad" : ""}` }, el("b", null, formatNumber(s.mismatched)), " with a gap"),
            ),
          ),
          wire(s.mismatched > 0 ? "break" : s.routes > 0 ? "ok" : "ghost"),
          resolutionNode("Backend Routes", s.routes),
        ),
        ratio === null
          ? el("p", { class: "ratio" }, "No supported relationships evaluated.")
          : el(
              "p",
              { class: "ratio" },
              el("strong", null, "Supported Relationships Matched: "),
              `${formatNumber(s.matched)} of ${formatNumber(s.matched + s.mismatched)} (${Math.round(ratio * 100)}%)`,
            ),
        el(
          "p",
          { class: "muted fineprint" },
          "A descriptive count over the checks TraceGap currently supports. It is not a measure of overall software quality or integrity.",
        ),
      ),

      el(
        "section",
        { class: "panel panel--pad", "aria-labelledby": "lang-title" },
        el("h2", { id: "lang-title" }, "Detected source languages"),
        languageTotal === 0
          ? el("p", { class: "muted" }, "No source files were detected.")
          : [
              el(
                "div",
                { class: "langbar", role: "img", "aria-label": languages.map(([l, c]) => `${l}: ${c}`).join(", ") },
                ...languages.map(([lang, count], i) =>
                  el("span", { style: { flexGrow: String(count), background: PALETTE[i % PALETTE.length] }, title: `${lang}: ${count}` }),
                ),
              ),
              el(
                "ul",
                { class: "legend" },
                ...languages.map(([lang, count], i) =>
                  el(
                    "li",
                    null,
                    el("span", { class: "legend__swatch", style: { background: PALETTE[i % PALETTE.length] } }),
                    lang,
                    el("span", { class: "muted" }, ` ${formatNumber(count)}`),
                  ),
                ),
              ),
            ],
      ),

      el(
        "section",
        { class: "panel panel--pad", "aria-labelledby": "cov-title" },
        el("h2", { id: "cov-title" }, "Analyzer coverage"),
        el(
          "ul",
          { class: "coverage" },
          ...COVERAGE.map((item) =>
            el(
              "li",
              null,
              chip(COVERAGE_LABEL[item.status], COVERAGE_TONE[item.status]),
              el("span", null, item.id ? el("code", null, item.id) : null, item.id ? " " : null, item.name),
            ),
          ),
        ),
        scan.resolvedMountedRoutes
          ? el("p", { class: "muted fineprint" }, `This scan resolved ${plural(scan.resolvedMountedRoutes.length, "mounted route")}.`)
          : null,
      ),
    ),

    s.findings > 0
      ? el(
          "div",
          { class: "cta-row" },
          button(`Review ${plural(s.findings, "finding")}`, { variant: "primary", icon: icon("arrow", 16), onClick: () => navigate("#/findings") }),
        )
      : s.matched + s.mismatched === 0
        ? notice(
            "info",
            "No findings, but nothing was evaluated.",
            "No supported frontend-to-backend relationships were found in this project, so this result says nothing about its API consistency.",
          )
        : notice(
            "ok",
            "No gaps were detected by the currently supported checks.",
            "This is not proof that the complete application is defect-free. Only the relationships listed under Analyzer coverage were checked.",
          ),
  );
}
