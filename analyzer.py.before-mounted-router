import os
import re
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import urlparse


ENGINE_VERSION = "0.3.0"


# Files currently supported by our first analyzer
JS_EXTENSIONS = {
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
}


# Folders that hold dependencies, build output or tool caches. Their contents are
# not the uploaded project's own source, so they are never analyzed. (A scan of a
# real project reported a "finding" from node_modules/.vite/deps/firebase_auth.js
# before this list existed.)
IGNORED_DIRS = {
    "node_modules",
    ".git",
    ".svn",
    ".hg",
    "dist",
    "build",
    ".next",
    ".nuxt",
    ".vite",
    ".turbo",
    ".parcel-cache",
    ".cache",
    "coverage",
    ".venv",
    "venv",
    ".idea",
    ".vscode",
    # more dependency, build-output and cache folders
    "out",
    "target",
    "vendor",
    "bower_components",
    "jspm_packages",
    "site-packages",
    "storybook-static",
    ".output",
    ".svelte-kit",
    ".angular",
    ".expo",
    ".yarn",
    ".pnpm-store",
    ".gradle",
    ".tox",
    ".nox",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".eggs",
}

# Generated or bundled files that are never application-owned source.
GENERATED_SUFFIXES = (".min.js", ".min.mjs", ".bundle.js", ".chunk.js", ".map", ".d.ts")

# Archive noise that is skipped silently (not reported as "skipped dependencies").
SILENT_DIRS = {"__MACOSX", "__pycache__"}


# Stable rule identifiers for the findings this engine can produce today.
RULE_IDS = {
    "API_ROUTE_MISMATCH": "API-001",
    "HTTP_METHOD_MISMATCH": "API-002",
}
REQUEST_SCOPE_LOCAL = "LOCAL"
REQUEST_SCOPE_EXTERNAL = "EXTERNAL"
REQUEST_SCOPE_UNRESOLVED = "UNRESOLVED"


# What the engine can and cannot do. The UI renders this verbatim, so the
# "Coverage" page can never claim more than the backend declares.
CAPABILITIES = {
    "engine": "TraceGap static analyzer",
    "version": ENGINE_VERSION,
    "rules": [
        {"id": "API-001", "name": "Frontend request has no matching backend route", "status": "implemented"},
        {"id": "API-002", "name": "Route exists, but with a different HTTP method", "status": "implemented"},
        {"id": "CHAIN-001", "name": "Feature chain has a missing link", "status": "planned"},
        {"id": "DB-001", "name": "Handler never reaches a supported database operation", "status": "planned"},
        {"id": "AUTH-001", "name": "Protected backend operation has no authorization guard", "status": "planned"},
        {"id": "MOCK-001", "name": "Hard-coded or simulated implementation", "status": "planned"},
        {"id": "SEC-001", "name": "Selected static security violations", "status": "planned"},
    ],
    "features": [
        {"name": "ZIP upload with path-traversal protection", "status": "implemented"},
        {"name": "axios and fetch call extraction (.js .jsx .ts .tsx)", "status": "implemented"},
        {"name": "Express route extraction (app.* and router.*)", "status": "implemented"},
        {"name": "Method + path matching with related-route suggestion", "status": "implemented"},
        {"name": "Dependency and build folders skipped", "status": "implemented"},
        {"name": "Mounted router resolution (app.use prefix + router path)", "status": "planned"},
        {"name": "Path parameter normalization (:id and ${id})", "status": "planned"},
        {"name": "axios baseURL and axios.create instances", "status": "planned"},
        {"name": "UNRESOLVED result for dynamic URLs", "status": "planned"},
        {"name": "Syntax-aware parsing (Tree-sitter)", "status": "planned"},
        {"name": "Handler to database mapping", "status": "planned"},
        {"name": "Authorization mapping", "status": "planned"},
        {"name": "Evidence schema and PostgreSQL scan history", "status": "planned"},
        {"name": "AI explanation and verified repair", "status": "planned"},
    ],
}


# ---------------------------------------------------------
# REGULAR EXPRESSIONS FOR HTTP / API PATTERNS
# ---------------------------------------------------------

AXIOS_PATTERN = re.compile(
    r"""axios\.(get|post|put|delete|patch)\s*
        \(\s*
        ["'`]([^"'`]+)["'`]""",
    re.IGNORECASE | re.VERBOSE,
)


FETCH_PATTERN = re.compile(
    r"""fetch\s*
        \(\s*
        ["'`]([^"'`]+)["'`]
        (?P<rest>.*?)\)""",
    re.IGNORECASE | re.VERBOSE | re.DOTALL,
)


METHOD_PATTERN = re.compile(
    r"""method\s*:\s*
        ["'`](GET|POST|PUT|DELETE|PATCH)["'`]""",
    re.IGNORECASE | re.VERBOSE,
)


BACKEND_ROUTE_PATTERN = re.compile(
    r"""(?:app|router)\.
        (get|post|put|delete|patch)
        \s*\(\s*
        ["'`]([^"'`]+)["'`]""",
    re.IGNORECASE | re.VERBOSE,
)


# ---------------------------------------------------------
# HELPER FUNCTIONS
# ---------------------------------------------------------

def get_line_number(
    content: str,
    position: int
) -> int:

    return (
        content.count(
            "\n",
            0,
            position
        ) + 1
    )


def get_line_text(
    content: str,
    position: int
) -> str:
    """The source line containing `position`, trimmed. Used as evidence."""

    start = content.rfind("\n", 0, position) + 1
    end = content.find("\n", position)

    if end == -1:
        end = len(content)

    return content[start:end].strip()[:240]
def classify_request_path(path: str) -> str:
    value = path.strip()

    if not value:
        return REQUEST_SCOPE_UNRESOLVED

    parsed = urlparse(value)

    # Absolute URL to another service
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return REQUEST_SCOPE_EXTERNAL

    # Local dynamic path is still resolvable:
    # /api/users/${id}
    if value.startswith("/"):
        return REQUEST_SCOPE_LOCAL

    # Base URL comes from configuration/environment.
    if (
        "${" in value
        or "process.env" in value
        or "import.meta.env" in value
    ):
        return REQUEST_SCOPE_UNRESOLVED

    # Relative URLs such as api/users are treated
    # as application-local for now.
    return REQUEST_SCOPE_LOCAL

def normalize_path(path: str) -> str:
    path = path.strip()

    # Remove query string
    path = path.split("?")[0]

    # Remove fragment
    path = path.split("#")[0]

    # Frontend template parameter:
    # /api/users/${userId}
    # ->
    # /api/users/:param
    path = re.sub(
        r"\$\{[^}]+\}",
        ":param",
        path,
    )

    # Express parameter:
    # /api/users/:id
    # ->
    # /api/users/:param
    path = re.sub(
        r":[A-Za-z_][A-Za-z0-9_]*",
        ":param",
        path,
    )

    if (
        path
        and not path.startswith("/")
        and not path.startswith("http")
    ):
        path = "/" + path

    if (
        len(path) > 1
        and path.endswith("/")
    ):
        path = path[:-1]

    return path.lower()

# ---------------------------------------------------------
# PROJECT FILE DISCOVERY
# ---------------------------------------------------------

def walk_project(
    project_dir: Path
) -> tuple[list[Path], dict[str, int]]:
    """List the project's own files, skipping dependency and build folders.

    Returns (files, ignored) where `ignored` maps a skipped folder name
    (for example "node_modules") to how many files it contained. Skipped folders
    are pruned, so their contents are never opened.
    """

    files: list[Path] = []
    ignored: dict[str, int] = {}

    # A ZIP made from a single folder has that folder as its only top-level
    # entry. Its name (even "build" or "dist") is the project, not a build output.
    top = [p for p in project_dir.iterdir() if p.name not in SILENT_DIRS]
    project_root = top[0] if len(top) == 1 and top[0].is_dir() else None

    for current, dirnames, filenames in os.walk(project_dir):

        kept = []

        for name in sorted(dirnames):

            if name in SILENT_DIRS:
                continue

            if Path(current) / name == project_root:
                kept.append(name)
                continue

            if name in IGNORED_DIRS:
                skipped = sum(
                    len(names)
                    for _, _, names in os.walk(Path(current) / name)
                )
                ignored[name] = ignored.get(name, 0) + skipped
                continue

            kept.append(name)

        dirnames[:] = kept

        for name in sorted(filenames):

            if name.startswith("._"):
                continue

            if name.lower().endswith(GENERATED_SUFFIXES):
                ignored["generated files"] = ignored.get("generated files", 0) + 1
                continue

            files.append(Path(current) / name)

    return files, ignored


# ---------------------------------------------------------
# FRONTEND HTTP CALL EXTRACTION
# ---------------------------------------------------------

def extract_frontend_calls(
    content: str,
    file_path: str
) -> list[dict]:

    calls = []

    # Detect Axios calls
    for match in AXIOS_PATTERN.finditer(content):
        method = match.group(1).upper()
        path = match.group(2)

        calls.append(
            {
                "type": "frontend_request",
                "library": "axios",
                "method": method,
                "path": path,
                "normalizedPath": normalize_path(path),
                "file": file_path,
                "line": get_line_number(content, match.start()),
                "snippet": get_line_text(content, match.start()),
            }
        )

    # Detect fetch() calls
    for match in FETCH_PATTERN.finditer(content):
        path = match.group(1)
        rest = match.group("rest") or ""

        method_match = METHOD_PATTERN.search(rest)

        if method_match:
            method = method_match.group(1).upper()
        else:
            method = "GET"

        calls.append(
            {
                "type": "frontend_request",
                "library": "fetch",
                "method": method,
                "path": path,
                "normalizedPath": normalize_path(path),
                "file": file_path,
                "line": get_line_number(content, match.start()),
                "snippet": get_line_text(content, match.start()),
            }
        )

    return calls


# ---------------------------------------------------------
# BACKEND ROUTE EXTRACTION
# ---------------------------------------------------------

def extract_backend_routes(
    content: str,
    file_path: str
) -> list[dict]:

    routes = []

    for match in BACKEND_ROUTE_PATTERN.finditer(content):
        method = match.group(1).upper()
        path = match.group(2)

        routes.append(
            {
                "type": "backend_route",
                "method": method,
                "path": path,
                "normalizedPath": normalize_path(path),
                "file": file_path,
                "line": get_line_number(content, match.start()),
                "snippet": get_line_text(content, match.start()),
            }
        )

    return routes

# ---------------------------------------------------------
# FIND POSSIBLY RELATED BACKEND ROUTE
# ---------------------------------------------------------

def find_related_route(
    request: dict,
    routes: list[dict]
):

    best_route = None
    best_score = 0

    for route in routes:
        if route["method"] != request["method"]:
            continue

        score = SequenceMatcher(
            None,
            request["normalizedPath"],
            route["normalizedPath"],
        ).ratio()

        if score > best_score:
            best_score = score
            best_route = route

    if best_score >= 0.45:
        return {
            "route": best_route,
            "similarity": round(best_score, 2)
        }

    return None


# ---------------------------------------------------------
# CROSS-LAYER MATCHING
# ---------------------------------------------------------

def compare_calls_and_routes(
    frontend_calls: list[dict],
    backend_routes: list[dict]
) -> dict:

    findings = []
    matches = []
    matched = 0

    external_requests = []
    unresolved_requests = []

    for request in frontend_calls:

        if request.get("scope") == REQUEST_SCOPE_EXTERNAL:
            external_requests.append(request)
            continue

        if request.get("scope") == REQUEST_SCOPE_UNRESOLVED:
            unresolved_requests.append(request)
            continue

        exact_match = None

        for route in backend_routes:
            if (
                request["method"] == route["method"]
                and request["normalizedPath"] == route["normalizedPath"]
            ):
                exact_match = route
                break

        if exact_match:
            matched += 1

            matches.append(
                {
                    "frontend": request,
                    "backend": exact_match,
                }
            )

            continue

        method_mismatch = None

        for route in backend_routes:
            if (
                request["normalizedPath"] == route["normalizedPath"]
                and request["method"] != route["method"]
            ):
                method_mismatch = route
                break

        if method_mismatch:
            findings.append(
                {
                    "ruleId": RULE_IDS["HTTP_METHOD_MISMATCH"],
                    "category": "HTTP_METHOD_MISMATCH",
                    "severity": "HIGH",
                    "status": "VERIFIED_MISMATCH",
                    "message": (
                        "The API path exists, but the frontend "
                        "and backend use different HTTP methods."
                    ),
                    "frontend": request,
                    "backend": method_mismatch,
                }
            )

            continue

        related = find_related_route(
            request,
            backend_routes
        )

        finding = {
            "ruleId": RULE_IDS["API_ROUTE_MISMATCH"],
            "category": "API_ROUTE_MISMATCH",
            "severity": "HIGH",
            "status": "VERIFIED_MISMATCH",
            "message": (
                "The frontend makes an API request for which "
                "no exact backend route was discovered."
            ),
            "frontend": request,
            "possibleRelatedRoute": related,
        }

        findings.append(finding)

    return {
        "matched": matched,
        "mismatched": len(findings),
        "findings": findings,
        "matches": matches,
        "externalRequests": external_requests,
        "unresolvedRequests": unresolved_requests,
    }
# ---------------------------------------------------------
# MAIN PROJECT ANALYSIS FUNCTION
# ---------------------------------------------------------

def analyze_project(
    project_dir: Path,
    files: list[Path] | None = None
) -> dict:
    """Analyze a project folder.

    `files` may be passed when the caller has already walked the project
    (see `walk_project`), which avoids walking it twice.
    """

    frontend_calls = []
    backend_routes = []

    if files is None:
        files, _ = walk_project(project_dir)

    for path in files:

        if not path.is_file():
            continue

        if (
            path.suffix.lower()
            not in JS_EXTENSIONS
        ):
            continue

        try:
            content = path.read_text(
                encoding="utf-8",
                errors="replace"
            )
        except Exception:
            continue

        relative_path = (
            path
            .relative_to(project_dir)
            .as_posix()
        )

        frontend_calls.extend(
            extract_frontend_calls(
                content,
                relative_path
            )
        )

        backend_routes.extend(
            extract_backend_routes(
                content,
                relative_path
            )
        )

    comparison = compare_calls_and_routes(
        frontend_calls,
        backend_routes
    )

    return {
    "frontendCalls": frontend_calls,
    "backendRoutes": backend_routes,

    "frontendCallCount": len(frontend_calls),
    "backendRouteCount": len(backend_routes),

    "matched": comparison["matched"],
    "mismatched": comparison["mismatched"],

    "findings": comparison["findings"],
    "matches": comparison["matches"],

    "externalRequests": comparison["externalRequests"],
    "externalRequestCount": len(
        comparison["externalRequests"]
    ),

    "unresolvedRequests": comparison["unresolvedRequests"],
    "unresolvedRequestCount": len(
        comparison["unresolvedRequests"]
    ),

        "frontendCalls": frontend_calls,
        "backendRoutes": backend_routes,
        "frontendCallCount": len(frontend_calls),
        "backendRouteCount": len(backend_routes),
        "matched": comparison["matched"],
        "mismatched": comparison["mismatched"],
        "findings": comparison["findings"],
        "matches": comparison["matches"],
    }
