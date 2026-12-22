import { MOUNTED_ROUTER_STATUS } from "../config.js";
import { clear, el, wire } from "../dom.js";
import { formatNumber } from "../format.js";
import { location, routeLabel, ruleTitle, statusLabel } from "../model.js";
import { noScanState } from "./overview.js";
import { chip, emptyState, evidenceBlock, notice, pageHeader, severityTone } from "./parts.js";

import { findingActions } from "./intelligence.js";

/** One finding, shared by the Findings page and the printable report. */
export function findingCard(f, scan = null) {
  const isMethod = f.category === "HTTP_METHOD_MISMATCH";
  const call = f.call;

  const hollow = f.ruleId === "MOCK-001";
  const expected = evidenceBlock({
    label: hollow ? "Handler evidence" : isMethod ? "Requested" : "Frontend expected",
    tone: "neutral",
    title: routeLabel(call),
    where: location(call),
    snippet: call.snippet,
  });

  let observed;
  let explanation;

  if (hollow) {
    observed = evidenceBlock({ label: "Observed", tone: "break", title: "Hard-coded success response",
      note: "Expected a supported meaningful handler operation." });
    explanation = f.message;
  } else if (isMethod && f.otherMethodRoute) {
    const route = f.otherMethodRoute;
    observed = evidenceBlock({
      label: "Available",
      tone: "break",
      title: routeLabel(route),
      where: location(route),
      snippet: route.snippet,
      note: `The path exists, but only for ${route.method}.`,
    });
    explanation = `The backend defines this path, but not for ${call.method}. The frontend and backend disagree about the HTTP method.`;
  } else if (f.related) {
    const { route, similarity } = f.related;
    observed = evidenceBlock({
      label: "Backend evidence",
      tone: "break",
      title: routeLabel(route),
      where: location(route),
      snippet: route.snippet,
      note: `Closest same-method route (${Math.round(similarity * 100)}% path similarity). A suggestion, not a confirmed match.`,
    });
    explanation =
      "The frontend request does not exactly match a supported backend route. A similar same-method backend route was discovered.";
  } else {
    observed = evidenceBlock({
      label: "Backend evidence",
      tone: "break",
      title: "No compatible supported backend route discovered.",
    });
    explanation = "The frontend request does not exactly match a supported backend route, and no similar same-method route was found.";
  }

  return el(
    "article",
    { class: `finding finding--${f.severity.toLowerCase() || "info"}` },
    el(
      "header",
      { class: "finding__head" },
      el(
        "div",
        { class: "finding__chips" },
        chip(f.severity || "UNRATED", severityTone(f.severity)),
        chip(f.confidence ?? f.category, "neutral"),
        chip(statusLabel(f.status), f.status.toUpperCase().startsWith("VERIFIED") ? "ok" : "warn"),
      ),
      el("span", { class: "finding__id" }, f.ruleId ? `${f.ruleId} · ${f.id}` : f.id),
    ),
    el("h3", { class: "finding__title" }, ruleTitle(f.category)),
    el("div", { class: "pair" }, expected, wire("break"), observed),
    el(
      "div",
      { class: "finding__explain" },
      f.impact ? el("div", {class:"advice"},
        el("h4", null, "What could happen"), el("p", null, f.impact),
        el("h4", null, "What to do next"), el("p", null, f.nextStep)) : null,
      el("h4", null, "How TraceGap found this"),
      el("p", null, explanation),
      f.category === "API_ROUTE_MISMATCH" && MOUNTED_ROUTER_STATUS !== "supported"
        ? el(
            "p",
            { class: "muted" },
            "Mounted Express routers are resolved experimentally. If this route is mounted under a prefix, confirm the prefix before treating this as a defect.",
          )
        : null,
    ),
    scan ? findingActions(scan, f) : null,
  );
}

export function findingsView({ scan, navigate }) {
  if (!scan) return noScanState(navigate);

  const all = scan.findings;
  const state = { severity: "all", category: "all", query: "" };
  const listHost = el("div", { class: "stack", "aria-live": "polite" });
  const countHost = el("p", { class: "muted result-count" });

  function renderList() {
    const q = state.query.trim().toLowerCase();
    const shown = all
      .filter((f) => state.severity === "all" || f.severity === state.severity)
      .filter((f) => state.category === "all" || f.category === state.category)
      .filter(
        (f) =>
          !q ||
          `${f.call.path} ${f.call.file} ${f.call.method} ${f.related?.route?.path ?? ""} ${f.otherMethodRoute?.path ?? ""}`
            .toLowerCase()
            .includes(q),
      );

    clear(countHost);
    countHost.append(`Showing ${formatNumber(shown.length)} of ${formatNumber(all.length)}`);

    clear(listHost);
    if (shown.length === 0) {
      listHost.append(emptyState("No findings match these filters", "Clear the search or choose “All” to see every finding."));
    } else {
      listHost.append(...shown.map(f => findingCard(f, scan)));
    }
  }

  if (all.length === 0) {
    const nothingToCompare = !scan.stats.matched && !scan.stats.mismatched;
    return el(
      "div",
      { class: "view" },
      pageHeader("Findings", `${scan.projectName}`),
      nothingToCompare
        ? notice(
            "info",
            "No requests could be compared.",
            scan.raw.assessment?.detail ?? "See Overview for the limits of this scan.",
          )
        : notice(
            "ok",
            "No gaps were detected by the currently supported checks.",
            "This is not proof that the complete application is defect-free. Only API path and HTTP method consistency between supported frontend calls and supported routes were checked.",
          ),
    );
  }

  const severities = [...new Set(all.map((f) => f.severity))];
  const categories = [...new Set(all.map((f) => f.category))];

  const select = (label, options, key) =>
    el(
      "label",
      { class: "field" },
      el("span", { class: "sr-only" }, label),
      el(
        "select",
        {
          onChange: (e) => {
            state[key] = e.target.value;
            renderList();
          },
        },
        ...options.map(([value, text]) => el("option", { value }, text)),
      ),
    );

  renderList();

  return el(
    "div",
    { class: "view" },
    pageHeader("Findings", `${formatNumber(all.length)} in ${scan.projectName}`),
    el(
      "div",
      { class: "filters" },
      el(
        "label",
        { class: "field field--grow" },
        el("span", { class: "sr-only" }, "Search findings"),
        el("input", {
          type: "search",
          placeholder: "Search by path, file or method",
          onInput: (e) => {
            state.query = e.target.value;
            renderList();
          },
        }),
      ),
      select("Severity", [["all", "All severities"], ...severities.map((s) => [s, s])], "severity"),
      select("Category", [["all", "All categories"], ...categories.map((c) => [c, c])], "category"),
    ),
    countHost,
    listHost,
  );
}
