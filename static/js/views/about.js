import { NOT_PROVEN, ROADMAP } from "../config.js";
import { el } from "../dom.js";
import { chip, pageHeader } from "./parts.js";

const STEPS = [
  "Receives a ZIP project.",
  "Safely extracts it into a temporary folder, rejecting unsafe archive paths.",
  "Discovers source files.",
  "Reads supported frontend HTTP-call syntax (axios and fetch).",
  "Reads supported Express route syntax (app.* and router.*).",
  "Normalizes method and path information.",
  "Compares the supported artifacts.",
  "Produces findings with source evidence.",
];

const section = (title, ...body) => el("section", { class: "panel panel--pad prose" }, el("h2", null, title), ...body);

export function aboutView() {
  return el(
    "div",
    { class: "view" },
    pageHeader("About Analysis", "Evidence-backed cross-layer gap detection for full-stack applications."),

    section(
      "How TraceGap currently works",
      el("ol", { class: "steps" }, ...STEPS.map((text) => el("li", null, text))),
      el("p", { class: "muted" }, "The extractors read source text with pattern matching. This is not syntax-tree (AST) analysis, and uploaded code is never executed."),
    ),

    section(
      "What TraceGap currently verifies",
      el("p", null, "Supported structural relationships between frontend and backend code:"),
      el(
        "ul",
        null,
        el("li", null, "Whether each supported frontend HTTP call has a backend route with the same method and path."),
        el("li", null, "Whether a path that exists on the backend is being called with a different HTTP method."),
      ),
    ),

    section(
      "What it does not currently prove",
      el("ul", { class: "cross" }, ...NOT_PROVEN.map((text) => el("li", null, text))),
    ),

    section(
      "How to read “verified”",
      el(
        "p",
        null,
        "A verified mismatch means verified within TraceGap's currently supported extraction and comparison rules. It does not mean TraceGap completely understands the whole application.",
      ),
      el(
        "p",
        null,
        "“No gaps were detected” likewise means no gap was found by the checks that exist today. It is not proof that an application is defect-free.",
      ),
    ),

    section(
      "Roadmap",
      el("p", { class: "muted" }, "None of the following is implemented in this version."),
      el(
        "ul",
        { class: "roadmap" },
        ...ROADMAP.map((text) => el("li", null, chip("Planned"), text)),
      ),
    ),
  );
}
