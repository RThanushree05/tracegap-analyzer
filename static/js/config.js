// Product statements the interface makes about itself. Keep them true.
// Everything numeric on screen comes from the analyzer's response, never from here.

export const PROTOTYPE_VERSION = "V0.4";

export const MOUNTED_ROUTER_STATUS = "supported";

/** "Current analysis profile" on the New Scan page. */
export const ANALYSIS_PROFILE = [
  { name: "ZIP project ingestion", status: "supported" },
  { name: "Axios HTTP calls", status: "supported" },
  { name: "fetch HTTP calls", status: "supported" },
  { name: "HTML form actions", status: "supported" },
  { name: "Django, Flask and FastAPI routes", status: "experimental" },
  { name: "Express routes", status: "supported" },
  { name: "API path consistency", status: "supported" },
  { name: "HTTP method consistency", status: "supported" },
  { name: "Express mounted routers", status: MOUNTED_ROUTER_STATUS },
];

/** "Analyzer coverage" on the Overview page. */
export const COVERAGE = [
  { id: "", name: "Python route and view detection", status: "experimental" },
  { id: "", name: "HTML form requests", status: "active" },
  { id: "API-001", name: "Missing or path-incompatible backend route", status: "active" },
  { id: "API-002", name: "HTTP method incompatibility", status: "active" },
  { id: "", name: "Mounted router resolution", status: MOUNTED_ROUTER_STATUS === "supported" ? "active" : "experimental" },
  { id: "", name: "Named handler mapping", status: "active" },
  { id: "", name: "Model-call mapping", status: "experimental" },
  { id: "", name: "Authorization analysis", status: "planned" },
  { id: "", name: "Digital Twin", status: "active" },
  { id: "MOCK-001", name: "Possible hollow implementation", status: "experimental" },
];

export const ROADMAP = [
  "Tree-sitter parsing",
  "Prisma / database mapping",
  "Authorization mapping",
  "Semgrep / ESLint integration",
  "Requirement traceability",
  "Scan history",
  "Command-line interface",
  "Runtime verification",
];

export const NOT_PROVEN = [
  "Runtime correctness",
  "Database correctness",
  "Business-logic correctness",
  "Arbitrary framework compatibility",
  "Complete security",
  "Requirement satisfaction",
  "Production readiness",
];
