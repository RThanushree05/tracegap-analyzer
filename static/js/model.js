// Turns the analyzer's JSON (POST /api/upload) into the shape the views use.
//
// The response contract, as the backend returns it today:
//   projectName, filesScanned, sourceFiles, totalLines, extensions{}, languages{},
//   files[{path, extension, language, isSourceCode, lines, sizeBytes}] (first 200),
//   analysis{ frontendCalls[], backendRoutes[], frontendCallCount, backendRouteCount,
//             matched, mismatched, findings[] }
// Optional fields are used when present and never required: engineVersion,
// analysisMs, ignored{}, analysis.matches[], analysis.resolvedMountedRoutes[],
// finding.ruleId, and a `snippet` on calls/routes.

const RULES = {
  POSSIBLE_HOLLOW_IMPLEMENTATION: { ruleId: "MOCK-001", title: "Possible hollow implementation" },
  API_ROUTE_MISMATCH: { ruleId: "API-001", title: "Missing or path-incompatible backend route" },
  HTTP_METHOD_MISMATCH: { ruleId: "API-002", title: "HTTP method incompatibility" },
};

const num = (value, fallback = 0) => (Number.isFinite(Number(value)) ? Number(value) : fallback);
const list = (value) => (Array.isArray(value) ? value : []);

export function ruleTitle(category) {
  return RULES[category]?.title ?? category;
}

/** Evidence-filter bucket for a file's language. */
export function languageBucket(language = "") {
  if (/javascript/i.test(language)) return "JavaScript";
  if (/typescript/i.test(language)) return "TypeScript";
  if (/python/i.test(language)) return "Python";
  return "Other";
}

export function normalizeScan(raw, meta) {
  if (!raw || typeof raw !== "object" || typeof raw.analysis !== "object" || raw.analysis === null) {
    throw new Error("The analyzer response did not contain an analysis section.");
  }

  const a = raw.analysis;
  const files = list(raw.files);
  const calls = list(a.frontendCalls);
  const routes = list(a.backendRoutes);

  const findings = list(a.findings).map((f, i) => ({
    id: f.id ?? `F-${String(i + 1).padStart(3, "0")}`,
    ruleId: f.ruleId ?? RULES[f.category]?.ruleId ?? "",
    category: String(f.category ?? "UNKNOWN"),
    severity: String(f.severity ?? "").toUpperCase(),
    status: String(f.status ?? ""),
    message: String(f.message ?? ""),
    call: f.frontend ?? f.evidence?.[0] ?? {},
    impact: f.impact, nextStep: f.nextStep,
    confidence: f.confidence,
    expected: f.expected,
    observed: f.observed,
    repairSupported: f.repairSupported,
    // Same path, different method (API-002): the route that exists.
    otherMethodRoute: f.backend ?? null,
    // Same method, similar path (API-001): a suggestion, not a match.
    related: f.possibleRelatedRoute?.route
      ? { route: f.possibleRelatedRoute.route, similarity: num(f.possibleRelatedRoute.similarity, 0) }
      : null,
  }));

  const matched = num(a.matched);
  const mismatched = num(a.mismatched, findings.length);

  return {
    raw,
    projectName: String(raw.projectName ?? "Untitled project"),
    scannedAt: raw.scannedAt ?? meta.scannedAt,
    elapsedMs: meta.elapsedMs,
    analysisMs: raw.analysisMs ?? null,
    engineVersion: raw.engineVersion ?? null,
    stats: {
      filesScanned: num(raw.filesScanned, files.length),
      sourceFiles: num(raw.sourceFiles),
      totalLines: num(raw.totalLines),
      calls: num(a.frontendCallCount, calls.length),
      routes: num(a.backendRouteCount, routes.length),
      matched,
      mismatched,
      findings: findings.length,
    },
    languages: raw.languages ?? {},
    ignored: raw.ignored ?? {},
    files,
    calls,
    routes,
    matches: Array.isArray(a.matches) ? a.matches : null,
    resolvedMountedRoutes: Array.isArray(a.resolvedMountedRoutes) ? a.resolvedMountedRoutes : null,
    findings,
  };
}

/** matched / (matched + mismatched), or null when nothing was evaluated. */
export function matchedRatio(scan) {
  const total = scan.stats.matched + scan.stats.mismatched;
  return total === 0 ? null : scan.stats.matched / total;
}

export const routeLabel = (x) => `${x.method ?? "?"} ${x.path ?? "?"}`;
export const location = (x) => (x.file ? `${x.file} · line ${x.line ?? "?"}` : "");
export const statusLabel = (status) => status.replace(/_/g, " ");
