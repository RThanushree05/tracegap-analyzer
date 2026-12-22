import { proof } from "./guide.js";
import { clear, el } from "../dom.js";
import { formatBytes, formatNumber } from "../format.js";
import { languageBucket, location } from "../model.js";
import { noScanState } from "./overview.js";
import { button, chip, notice, pageHeader, table } from "./parts.js";

const FILTERS = ["All", "JavaScript", "TypeScript", "Python", "Other"];
const PAGE = 100;

export function evidenceView({ scan, navigate }) {
  if (!scan) return noScanState(navigate);

  const state = { filter: "All", query: "", limit: PAGE };
  const chipsHost = el("div", { class: "segmented", role: "group", "aria-label": "Filter by language" });
  const tableHost = el("div");
  const moreHost = el("div");
  const countHost = el("p", { class: "muted result-count", "aria-live": "polite" });

  function renderFiles() {
    const q = state.query.trim().toLowerCase();
    const rows = scan.files.filter(
      (f) => (state.filter === "All" || languageBucket(f.language) === state.filter) && (!q || f.path.toLowerCase().includes(q)),
    );

    clear(chipsHost);
    chipsHost.append(
      ...FILTERS.map((name) => {
        const n = name === "All" ? scan.files.length : scan.files.filter((f) => languageBucket(f.language) === name).length;
        return el(
          "button",
          {
            type: "button",
            class: `segmented__btn${state.filter === name ? " segmented__btn--on" : ""}`,
            "aria-pressed": String(state.filter === name),
            onClick: () => {
              state.filter = name;
              state.limit = PAGE;
              renderFiles();
            },
          },
          `${name} (${formatNumber(n)})`,
        );
      }),
    );

    clear(countHost);
    countHost.append(
      `Showing ${formatNumber(Math.min(rows.length, state.limit))} of ${formatNumber(rows.length)} listed files` +
        (scan.stats.filesScanned > scan.files.length
          ? ` · the analyzer lists the first ${formatNumber(scan.files.length)} of ${formatNumber(scan.stats.filesScanned)} scanned files`
          : ""),
    );

    clear(tableHost);
    tableHost.append(
      rows.length === 0
        ? el("p", { class: "muted" }, "No files match this filter.")
        : table(
            ["File", "Language", "Source / Other", "Lines", "Size"],
            rows.slice(0, state.limit).map((f) => [
              el("span", { class: "mono", title: f.path }, f.path),
              f.language,
              f.isSourceCode ? "Source" : "Other",
              f.lines == null ? "—" : formatNumber(f.lines),
              formatBytes(f.sizeBytes),
            ]),
            { numeric: [3, 4], caption: "Files inspected" },
          ),
    );

    clear(moreHost);
    if (rows.length > state.limit) {
      moreHost.append(
        button(`Show more (${formatNumber(rows.length - state.limit)} left)`, {
          onClick: () => {
            state.limit += PAGE;
            renderFiles();
          },
        }),
      );
    }
  }

  const callRows = scan.calls.map((c) => [
    el("span", { class: "mono" }, c.method),
    el("span", { class: "mono" }, c.path),
    c.library ?? "—",
    el("span", { class: "mono" }, location(c)),
    c.snippet ? el("span", { class: "mono muted" }, c.snippet) : "—",
  ]);

  const routeRows = scan.routes.map((r) => [
    el("span", { class: "mono" }, r.method==="UNKNOWN"?"Check view":r.method),
    el("span", { class: "mono" }, r.path+(r.handler?" → "+r.handler:"")),
    el("span", { class: "mono" }, location(r)),
    r.snippet ? el("span", { class: "mono muted" }, r.snippet) : "—",
  ]);

  renderFiles();

  return el(
    "div",
    { class: "view" },
    pageHeader("Evidence", "See the exact lines behind each result. The address tells you where a request goes. The HTTP method tells the server what action to take."),
    proof(scan),
    scan.calls.some(c=>c.scope!=="LOCAL" || c.resolution) ?
      el("section",{class:"panel panel--pad directory"},
        el("h2",null,"Requests that need context"),
        scan.calls.filter(c=>c.scope!=="LOCAL" || c.resolution).map(c=>el("details",null,
          el("summary",null,c.method+" "+(c.pathBeforeResolution||c.path)),
          el("p",null,location(c)+" · "+c.reason),
          c.possiblePath?el("p",null,"A route has the same path suffix "+c.possiblePath+". Confirm the configured server before counting a match."):null))) : null,
    scan.raw.analysis.pythonSymbols?.length ?
      el("details",{class:"panel panel--pad directory"},el("summary",null,"Python declarations · "+scan.raw.analysis.pythonSymbols.length),
        table(["Name","Location"],scan.raw.analysis.pythonSymbols.map(x=>[x.name,location(x)]))) : null,

    el(
      "section",
      { class: "panel panel--pad" },
      el("h2", null, "Request and route directory"),
      el("p", { class: "muted section-note" }, "Browse all detected calls and routes, including those without a match."),

      el(
        "details",
        { class: "artifact", open: false },
        el("summary", null, "Frontend calls ", chip(formatNumber(scan.calls.length))),
        scan.calls.length === 0
          ? el("p", { class: "muted" }, "No supported requests or HTML form actions were found.")
          : table(["Method", "Path", "Library", "Location", "Source line"], callRows, { caption: "Frontend calls" }),
      ),

      el(
        "details",
        { class: "artifact", open: false },
        el("summary", null, "Backend routes ", chip(formatNumber(scan.routes.length))),
        scan.routes.length === 0
          ? el("p", { class: "muted" }, "No supported server routes were found.")
          : table(["Method", "Path", "Location", "Source line"], routeRows, { caption: "Backend routes" }),
      ),
    ),

    el(
      "details",
      { class: "panel panel--pad directory" },
      el("summary", null, "Files analyzed · "+scan.stats.filesScanned),
      scan.files.length === 0 ? notice("warn", "The analyzer did not list any files.") : null,
      el(
        "div",
        { class: "filters" },
        chipsHost,
        el(
          "label",
          { class: "field field--grow" },
          el("span", { class: "sr-only" }, "Filter files by path"),
          el("input", {
            type: "search",
            placeholder: "Filter by path",
            onInput: (e) => {
              state.query = e.target.value;
              state.limit = PAGE;
              renderFiles();
            },
          }),
        ),
      ),
      countHost,
      tableHost,
      moreHost,
    ),
  );
}
