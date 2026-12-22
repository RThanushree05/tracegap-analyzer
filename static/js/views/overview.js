import { COVERAGE } from "../config.js";
import { el, icon, wire } from "../dom.js";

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

  const languages = Object.entries(scan.languages).sort((a, b) => b[1] - a[1]);
  const languageTotal = languages.reduce((n, [, count]) => n + count, 0);

  const meta = [
    `Scanned ${formatDate(scan.scannedAt)}`,
    scan.analysisMs != null ? `analysis ${formatDuration(scan.analysisMs)}` : `request ${formatDuration(scan.elapsedMs)}`,
    scan.engineVersion ? `analyzer ${scan.engineVersion}` : null,
  ]
    .filter(Boolean)
    .join(" · ");

  const evaluated = s.matched + s.mismatched;
  const supportedScore = evaluated ? Math.floor((s.matched / evaluated) * 100) : null;
  const assessment = scan.raw.assessment;
  const stack = scan.raw.compatibility ?? {};
  const first = scan.findings[0];
  const detected = [stack.frontend, stack.backend, ...(stack.languages ?? [])].filter(Boolean).join(" · ");
  const twinStats = scan.raw.analysis.digitalTwin?.stats;
  const aiReady = Boolean(scan.raw.services?.ai);


  const dashboardHero = el(
    "section",
    { class: "dashboard-hero", "aria-label": "Integrity snapshot" },
    el(
      "div",
      { class: "dashboard-copy" },
      el("span", { class: "eyebrow" }, detected || "API check"),
      el("h2", null, assessment?.title ?? "API check"),
      el("p", null, assessment?.detail ?? "Scan again for a summary."),
      assessment?.unassessed ? el("p", null, `Requests outside this comparison · ${assessment.unassessed}`) : null,
      el("p", null, "This checks how pages connect to the server. It cannot tell whether the app works when you run it."),
      el("div", { class: "dashboard-actions" },
        button("New scan", { icon: icon("upload", 15), onClick: () => navigate("#/scan") }),
        s.findings ? button("Review findings", { icon: icon("findings", 15), onClick: () => navigate("#/findings") }) : button("Review evidence",{onClick:()=>navigate("#/evidence")}),
        button("Explore Digital Twin", { icon: icon("twin", 15), onClick: () => navigate("#/twin") }),
      ),
    ),
    el("div", { class: "integrity-gauge" },
      el("div", { class: "gauge-ring", style: `--score:${supportedScore ?? 0}` },
        el("div", { class: "gauge-value" },
          el("strong", null, supportedScore == null ? "—" : `${supportedScore}%`),
          el("span", null, evaluated ? "route match" : "not assessed"),
        ),
      ),
    ),
  );

  const dashboardStrip = el("section", { class: "dashboard-strip", "aria-label": "Current scan signals" },
    el("article", { class: `signal-card${s.findings ? " signal-card--warn" : " signal-card--live"}` },
      el("span", null, "Findings"), el("strong", null, formatNumber(s.findings)), el("p", null, s.findings ? "Requires review" : evaluated ? "No gaps in checked requests" : "No API comparison")),
    el("article", { class: "signal-card" },
      el("span", null, "Digital Twin"), el("strong", null, twinStats ? `${formatNumber(twinStats.completeChains)} traced to a model` : "Unavailable"), el("p", null, twinStats ? "Requests with all five steps visible" : "Upload again to build graph")),
    el("article", { class: `signal-card${aiReady ? " signal-card--live" : ""}` },
      el("span", null, "Scan assistant"), el("strong", null, aiReady ? "Configured" : "Offline"), el("p", null, aiReady ? "Ask about the code in this scan" : "You can still review every finding")),
    el("article", { class: "signal-card" },
      el("span", null, "Project"), el("strong", null, scan.projectName), el("p", null, `${formatNumber(s.sourceFiles)} source files · ${formatNumber(s.totalLines)} lines`)),
  );

  return el(
    "div",
    { class: "view" },
    pageHeader(
      scan.projectName,
      meta,
      button("View health report", { variant:"primary", icon: icon("print", 16), onClick: () => navigate("#/report") }),
    ),

    dashboardHero,
    first?.impact ? el("section", {class:"next-fix"},
      el("div", null, el("span", {class:"eyebrow"}, "Review first"),
        el("h2", null, [first.call.method, first.call.path].join(" ")),
        el("p", {class:"muted"}, `${first.call.file} · line ${first.call.line}`)),
      el("div", null, el("p", null, first.impact), el("p", null, el("strong", null, "Next step  "), first.nextStep),
        button("See code evidence", { variant:"primary", onClick: () => navigate("#/evidence?finding="+first.id) }))) :
      evaluated ? notice("info", "Next step", "Try one matched action in the running app. Confirm the response and check that any saved change survives a reload.") : null,
    dashboardStrip,

    skipped.length
      ? notice(
          "info",
          "Files excluded from this scan",
          skipped.map(([name, n]) => `${name} (${plural(n, "file")})`).join(", "),
          ". Review exclusions before relying on the results.",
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
      ...(scan.raw.analysis.digitalTwin ? [
        metric("Graph artifacts", scan.raw.analysis.digitalTwin.stats.artifacts),
        metric("Graph relationships", scan.raw.analysis.digitalTwin.stats.relationships),
        metric("Complete request chains", scan.raw.analysis.digitalTwin.stats.completeChains),
        metric("Unresolved links", scan.raw.analysis.digitalTwin.stats.unresolved),
      ] : []),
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
              `${formatNumber(s.matched)} of ${formatNumber(s.matched + s.mismatched)} (${Math.floor(ratio * 100)}%)`,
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
