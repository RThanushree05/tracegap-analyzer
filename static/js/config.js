// Product statements the interface makes about itself. Keep them true.
// Everything numeric on screen comes from the analyzer's response, never from here.

export const PROTOTYPE_VERSION = "V0.3";

// The mounted-router resolver is experimental until fixtures/mounted-router
// passes end to end. When it does, change this to "supported".
export const MOUNTED_ROUTER_STATUS = "experimental";

/** "Current analysis profile" on the New Scan page. */
export const ANALYSIS_PROFILE = [
  { name: "ZIP project ingestion", status: "supported" },
  { name: "Axios HTTP calls", status: "supported" },
  { name: "fetch HTTP calls", status: "supported" },
  { name: "Express routes", status: "supported" },
  { name: "API path consistency", status: "supported" },
  { name: "HTTP method consistency", status: "supported" },
  { name: "Express mounted routers", status: MOUNTED_ROUTER_STATUS },
];

/** "Analyzer coverage" on the Overview page. */
export const COVERAGE = [
  { id: "API-001", name: "Missing or path-incompatible backend route", status: "active" },
  { id: "API-002", name: "HTTP method incompatibility", status: "active" },
  { id: "", name: "Mounted router resolution", status: MOUNTED_ROUTER_STATUS === "supported" ? "active" : "experimental" },
  { id: "", name: "Handler mapping", status: "planned" },
  { id: "", name: "Persistence analysis", status: "planned" },
  { id: "", name: "Authorization analysis", status: "planned" },
  { id: "", name: "Application integrity graph", status: "planned" },
];

export const ROADMAP = [
  "Tree-sitter parsing",
  "Handler / controller mapping",
  "Prisma / database mapping",
  "Authorization mapping",
  "Application integrity graph",
  "Hollow / mock implementation detection",
  "Semgrep / ESLint integration",
  "Evidence-grounded AI explanation",
  "Candidate repair and re-verification",
  "Requirement traceability",
  "Scan history",
  "Command-line interface",
  "Evaluation metrics",
  "Runtime verification",
];

/** Labels for the request lifecycle shown while a scan is running. */
export const STAGES = [
  "Extracting project",
  "Discovering source files",
  "Extracting HTTP calls",
  "Extracting backend routes",
  "Resolving relationships",
  "Evaluating checks",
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
