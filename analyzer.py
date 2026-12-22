import os
import re
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import urlparse

from digital_twin import build_twin


ENGINE_VERSION = "0.4.0"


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
    "POSSIBLE_HOLLOW_IMPLEMENTATION": "MOCK-001",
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
        {"id": "MOCK-001", "name": "Possible hollow implementation", "status": "implemented"},
        {"id": "SEC-001", "name": "Selected static security violations", "status": "planned"},
    ],
    "features": [
        {"name": "ZIP upload with path-traversal protection", "status": "implemented"},
        {"name": "axios and fetch call extraction (.js .jsx .ts .tsx)", "status": "implemented"},
        {"name": "Express route extraction (app.* and router.*)", "status": "implemented"},
        {"name": "Named Express route-to-handler resolution", "status": "implemented"},
        {"name": "Method + path matching with related-route suggestion", "status": "implemented"},
        {"name": "Dependency and build folders skipped", "status": "implemented"},
        {"name": "Mounted router resolution (app.use prefix + router path)", "status": "implemented"},
        {"name": "Path parameter normalization (:id and ${id})", "status": "implemented"},
        {"name": "axios.create instances with literal baseURL", "status": "implemented"},
        {"name": "HTML forms, selected Python routes and unresolved URL reasons", "status": "implemented"},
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



# Local module imports used by mounted Express routers.
COMMONJS_IMPORT_PATTERN = re.compile(
    r"""(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*
        require\(\s*["']([^"']+)["']\s*\)""",
    re.IGNORECASE | re.VERBOSE,
)

ES_IMPORT_PATTERN = re.compile(
    r"""import\s+([A-Za-z_$][\w$]*)\s+from\s*
        ["']([^"']+)["']""",
    re.IGNORECASE | re.VERBOSE,
)

ROUTER_MOUNT_PATTERN = re.compile(
    r"""(?:app|router)\.use\s*\(\s*
        ["'`]([^"'`]+)["'`]\s*,\s*
        ([A-Za-z_$][\w$]*)""",
    re.IGNORECASE | re.VERBOSE,
)



AXIOS_CREATE_PATTERN = re.compile(
    r"""(?:const|let|var)\s+
        ([A-Za-z_$][\w$]*)\s*=\s*
        axios\.create\s*
        \(\s*\{
        (?P<body>.*?)
        \}\s*\)""",
    re.IGNORECASE | re.VERBOSE | re.DOTALL,
)

AXIOS_BASE_URL_PATTERN = re.compile(
    r"""baseURL\s*:\s*
        ["'`]([^"'`]+)["'`]""",
    re.IGNORECASE | re.VERBOSE,
)



EXPRESS_INLINE_HANDLER_PATTERN = re.compile(
    r"""(?:app|router)\.
        (get|post|put|delete|patch)
        \s*\(\s*
        ["'`]([^"'`]+)["'`]
        \s*,\s*
        (?:async\s+)?
        \([^)]*\)
        \s*=>\s*
        \{
        (?P<body>.*?)
        \}
        \s*\)
    """,
    re.IGNORECASE | re.VERBOSE | re.DOTALL,
)



NAMED_ROUTE_HANDLER_PATTERN = re.compile(
    r"""(?:app|router)\.
        (get|post|put|delete|patch)
        \s*\(\s*
        ["'`]([^"'`]+)["'`]
        \s*,\s*
        ([A-Za-z_$][\w$]*)
        \s*\)
    """,
    re.IGNORECASE | re.VERBOSE,
)

FUNCTION_DECLARATION_PATTERN = re.compile(
    r"""(?:async\s+)?
        function\s+
        ([A-Za-z_$][\w$]*)
        \s*\(
    """,
    re.IGNORECASE | re.VERBOSE,
)

DESTRUCTURED_REQUIRE_PATTERN = re.compile(
    r"""(?:const|let|var)\s*
        \{\s*([^}]+)\s*\}
        \s*=\s*
        require\(\s*["']([^"']+)["']\s*\)
    """,
    re.IGNORECASE | re.VERBOSE,
)

NAMED_ES_IMPORT_PATTERN = re.compile(
    r"""import\s*
        \{\s*([^}]+)\s*\}
        \s*from\s*
        ["']([^"']+)["']
    """,
    re.IGNORECASE | re.VERBOSE,
)



DEFAULT_REQUIRE_PATTERN = re.compile(
    r"""(?:const|let|var)\s+
        ([A-Za-z_$][\w$]*)\s*=\s*
        require\(\s*["']([^"']+)["']\s*\)
    """,
    re.IGNORECASE | re.VERBOSE,
)

DEFAULT_ES_IMPORT_PATTERN = re.compile(
    r"""import\s+
        ([A-Za-z_$][\w$]*)\s+
        from\s+
        ["']([^"']+)["']
    """,
    re.IGNORECASE | re.VERBOSE,
)

FUNCTION_HEADER_PATTERN = re.compile(
    r"""(?:async\s+)?
        function\s+
        ([A-Za-z_$][\w$]*)
        \s*\([^)]*\)
        \s*\{
    """,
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

    try:
        parsed = urlparse(value)
    except ValueError:
        return REQUEST_SCOPE_UNRESOLVED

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

    # -----------------------------------------------------
    # Direct axios calls:
    # axios.get("/api/users")
    # -----------------------------------------------------

    for match in AXIOS_PATTERN.finditer(content):

        method = match.group(1).upper()
        path = match.group(2)

        calls.append(
            {
                "type": "frontend_request",
                "library": "axios",
                "method": method,
                "path": path,
                "scope": classify_request_path(path),
                "normalizedPath": normalize_path(path),
                "file": file_path,
                "line": get_line_number(
                    content,
                    match.start(),
                ),
                "snippet": get_line_text(
                    content,
                    match.start(),
                ),
            }
        )


    # -----------------------------------------------------
    # axios.create() instances:
    #
    # const api = axios.create({
    #     baseURL: "/api"
    # });
    #
    # api.post("/register")
    # ->
    # POST /api/register
    # -----------------------------------------------------

    axios_instances = {}

    for create_match in AXIOS_CREATE_PATTERN.finditer(
        content
    ):

        instance_name = create_match.group(1)
        body = create_match.group("body") or ""

        base_match = AXIOS_BASE_URL_PATTERN.search(
            body
        )

        if not base_match:
            continue

        axios_instances[instance_name] = (
            base_match.group(1)
        )


    for instance_name, base_url in axios_instances.items():

        instance_pattern = re.compile(
            r"\b"
            + re.escape(instance_name)
            + r"""\.(get|post|put|delete|patch)
                \s*\(\s*
                ["'`]([^"'`]+)["'`]""",
            re.IGNORECASE | re.VERBOSE,
        )

        for match in instance_pattern.finditer(
            content
        ):

            method = match.group(1).upper()
            request_path = match.group(2)

            # An absolute URL overrides axios baseURL.
            if (
                request_path.startswith("http://")
                or request_path.startswith("https://")
            ):
                effective_path = request_path

            elif base_url.endswith("/") and request_path.startswith("/"):
                effective_path = (
                    base_url.rstrip("/")
                    + request_path
                )

            elif (
                not base_url.endswith("/")
                and not request_path.startswith("/")
            ):
                effective_path = (
                    base_url
                    + "/"
                    + request_path
                )

            else:
                effective_path = (
                    base_url
                    + request_path
                )

            calls.append(
                {
                    "type": "frontend_request",
                    "library": "axios_instance",
                    "instance": instance_name,
                    "baseURL": base_url,
                    "method": method,
                    "path": effective_path,
                    "originalPath": request_path,
                    "scope": classify_request_path(
                        effective_path
                    ),
                    "normalizedPath": normalize_path(
                        effective_path
                    ),
                    "file": file_path,
                    "line": get_line_number(
                        content,
                        match.start(),
                    ),
                    "snippet": get_line_text(
                        content,
                        match.start(),
                    ),
                }
            )


    # -----------------------------------------------------
    # fetch()
    # -----------------------------------------------------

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
                "scope": classify_request_path(path),
                "normalizedPath": normalize_path(path),
                "file": file_path,
                "line": get_line_number(
                    content,
                    match.start(),
                ),
                "snippet": get_line_text(
                    content,
                    match.start(),
                ),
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


def join_route_paths(prefix: str, route_path: str) -> str:
    """Join an Express mount prefix with a child router path."""

    prefix = prefix.strip() or "/"
    route_path = route_path.strip() or "/"

    if not prefix.startswith("/"):
        prefix = "/" + prefix

    if not route_path.startswith("/"):
        route_path = "/" + route_path

    if prefix == "/":
        return route_path

    if route_path == "/":
        return prefix

    return prefix.rstrip("/") + "/" + route_path.lstrip("/")


def extract_imports(content: str) -> dict[str, str]:
    """Map router variables to their imported module paths."""

    imports = {}

    for match in COMMONJS_IMPORT_PATTERN.finditer(content):
        imports[match.group(1)] = match.group(2)

    for match in ES_IMPORT_PATTERN.finditer(content):
        imports[match.group(1)] = match.group(2)

    return imports


def extract_router_mounts(content: str) -> list[dict]:
    """Extract app.use('/prefix', routerVariable) relationships."""

    mounts = []

    for match in ROUTER_MOUNT_PATTERN.finditer(content):
        mounts.append(
            {
                "prefix": match.group(1),
                "routerVar": match.group(2),
                "line": get_line_number(content, match.start()),
                "snippet": get_line_text(content, match.start()),
            }
        )

    return mounts


def resolve_local_module(
    project_dir: Path,
    importer_file: str,
    specifier: str,
    known_files: set[str],
) -> str | None:
    """Resolve local JS/TS imports such as ./routes/authRoutes."""

    if not specifier.startswith("."):
        return None

    project_root = project_dir.resolve()

    importer = project_root / importer_file

    base = importer.parent / specifier

    candidates = []

    if base.suffix:
        candidates.append(base)

    else:
        for extension in (
            ".js",
            ".jsx",
            ".ts",
            ".tsx",
        ):
            candidates.append(
                base.with_suffix(extension)
            )

        for extension in (
            ".js",
            ".jsx",
            ".ts",
            ".tsx",
        ):
            candidates.append(
                base / f"index{extension}"
            )

    for candidate in candidates:

        try:
            relative = (
                candidate.resolve()
                .relative_to(project_root)
                .as_posix()
            )

        except ValueError:
            continue

        if relative in known_files:
            return relative

    return None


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

def make_evidence(
    artifact: dict,
    role: str
) -> dict:
    """Convert an extracted artifact into canonical evidence."""

    return {
        "role": role,
        "file": artifact.get("file"),
        "line": artifact.get("line"),
        "snippet": artifact.get("snippet"),
        "method": artifact.get("method"),
        "path": artifact.get("path"),
    }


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
                and request["normalizedPath"]
                == route["normalizedPath"]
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


        # -------------------------------------------------
        # API-002: path exists, HTTP method differs
        # -------------------------------------------------

        method_mismatch = None

        for route in backend_routes:
            if (
                request["normalizedPath"]
                == route["normalizedPath"]
                and request["method"]
                != route["method"]
            ):
                method_mismatch = route
                break

        if method_mismatch:

            finding_id = (
                f"F-{len(findings) + 1:03d}"
            )

            findings.append(
                {
                    # New canonical fields
                    "id": finding_id,
                    "ruleId": RULE_IDS[
                        "HTTP_METHOD_MISMATCH"
                    ],
                    "category": "HTTP_METHOD_MISMATCH",
                    "severity": "HIGH",
                    "confidence": "VERIFIED",
                    "status": "VERIFIED_MISMATCH",

                    "message": (
                        "The API path exists, but the "
                        "frontend and backend use different "
                        "HTTP methods."
                    ),

                    "expected": {
                        "method": request["method"],
                        "path": request["path"],
                    },

                    "observed": {
                        "kind": "HTTP_METHOD_MISMATCH",
                        "method": method_mismatch["method"],
                        "path": method_mismatch["path"],
                    },

                    "evidence": [
                        make_evidence(
                            request,
                            "FRONTEND_REQUEST",
                        ),
                        make_evidence(
                            method_mismatch,
                            "BACKEND_ROUTE",
                        ),
                    ],

                    # Existing fields retained for UI
                    "frontend": request,
                    "backend": method_mismatch,
                }
            )

            continue


        # -------------------------------------------------
        # API-001: no compatible local backend route
        # -------------------------------------------------

        related = find_related_route(
            request,
            backend_routes,
        )

        evidence = [
            make_evidence(
                request,
                "FRONTEND_REQUEST",
            )
        ]

        observed = {
            "kind": "NO_COMPATIBLE_ROUTE",
        }

        if related and related.get("route"):

            candidate = related["route"]

            evidence.append(
                make_evidence(
                    candidate,
                    "RELATED_BACKEND_ROUTE",
                )
            )

            observed["candidate"] = {
                "method": candidate.get("method"),
                "path": candidate.get("path"),
                "similarity": related.get(
                    "similarity"
                ),
            }


        finding_id = (
            f"F-{len(findings) + 1:03d}"
        )

        finding = {
            # Canonical fields
            "id": finding_id,
            "ruleId": RULE_IDS[
                "API_ROUTE_MISMATCH"
            ],
            "category": "API_ROUTE_MISMATCH",
            "severity": "HIGH",
            "confidence": "VERIFIED",
            "status": "VERIFIED_MISMATCH",

            "message": (
                "The frontend makes an API request for "
                "which no compatible backend route was "
                "discovered."
            ),

            "expected": {
                "method": request["method"],
                "path": request["path"],
            },

            "observed": observed,

            "evidence": evidence,

            # Existing fields retained for the UI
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



def detect_hollow_implementations(
    contents: dict[str, str],
    starting_index: int = 1,
) -> list[dict]:
    """
    Detect conservative examples of handlers that appear to
    immediately return a hard-coded success response without
    performing a meaningful operation.

    This is intentionally heuristic, therefore confidence is LIKELY.
    """

    findings = []

    meaningful_markers = (
        "await ",
        "service.",
        "repository.",
        "model.",
        "prisma.",
        "mongoose.",
        "db.",
        ".save(",
        ".create(",
        ".update(",
        ".delete(",
        "fetch(",
        "axios.",
    )

    for file_path, content in contents.items():

        for match in EXPRESS_INLINE_HANDLER_PATTERN.finditer(
            content
        ):
            method = match.group(1).upper()
            route_path = match.group(2)
            body = match.group("body") or ""

            lowered = body.lower()

            hardcoded_success = (
                "res.json" in lowered
                and (
                    "success: true" in lowered
                    or '"success": true' in lowered
                    or "'success': true" in lowered
                )
            )

            if not hardcoded_success:
                continue

            has_meaningful_operation = any(
                marker.lower() in lowered
                for marker in meaningful_markers
            )

            if has_meaningful_operation:
                continue

            finding_number = (
                starting_index + len(findings)
            )

            finding_id = (
                f"F-{finding_number:03d}"
            )

            evidence = {
                "role": "BACKEND_HANDLER",
                "file": file_path,
                "line": get_line_number(
                    content,
                    match.start(),
                ),
                "snippet": get_line_text(
                    content,
                    match.start(),
                ),
                "method": method,
                "path": route_path,
            }

            findings.append(
                {
                    "id": finding_id,
                    "ruleId": RULE_IDS[
                        "POSSIBLE_HOLLOW_IMPLEMENTATION"
                    ],
                    "category": (
                        "POSSIBLE_HOLLOW_IMPLEMENTATION"
                    ),
                    "severity": "MEDIUM",
                    "confidence": "LIKELY",
                    "status": "LIKELY_FINDING",

                    "message": (
                        "The backend handler appears to return "
                        "a hard-coded success response without "
                        "a supported meaningful operation."
                    ),

                    "expected": {
                        "kind": (
                            "MEANINGFUL_HANDLER_OPERATION"
                        ),
                        "method": method,
                        "path": route_path,
                    },

                    "observed": {
                        "kind": (
                            "HARDCODED_SUCCESS_RESPONSE"
                        ),
                    },

                    "evidence": [evidence],
                }
            )

    return findings



def extract_named_route_handlers(
    content: str,
    file_path: str,
) -> list[dict]:
    """Extract Express routes that point to named handlers."""

    handlers = []

    for match in NAMED_ROUTE_HANDLER_PATTERN.finditer(
        content
    ):
        handlers.append(
            {
                "type": "route_handler_reference",
                "method": match.group(1).upper(),
                "path": match.group(2),
                "handler": match.group(3),
                "file": file_path,
                "line": get_line_number(
                    content,
                    match.start(),
                ),
                "snippet": get_line_text(
                    content,
                    match.start(),
                ),
            }
        )

    return handlers


def find_matching_brace(
    content: str,
    opening_position: int,
) -> int | None:
    """Return the matching closing brace for a function body."""

    depth = 0

    for index in range(
        opening_position,
        len(content),
    ):
        char = content[index]

        if char == "{":
            depth += 1

        elif char == "}":
            depth -= 1

            if depth == 0:
                return index

    return None


def extract_handler_artifacts(
    content: str,
    file_path: str,
) -> list[dict]:
    """Extract named functions and retain their bodies."""

    artifacts = []

    masked = mask_js_literals(content)
    for match in FUNCTION_HEADER_PATTERN.finditer(masked):
        opening_brace = content.find(
            "{",
            match.start(),
            match.end(),
        )

        if opening_brace == -1:
            continue

        closing_brace = find_matching_brace(
            masked,
            opening_brace,
        )

        if closing_brace is None:
            continue

        body = content[
            opening_brace + 1:
            closing_brace
        ]

        artifacts.append(
            {
                "type": "FUNCTION",
                "name": match.group(1),
                "file": file_path,
                "line": get_line_number(
                    content,
                    match.start(),
                ),
                "snippet": get_line_text(
                    content,
                    match.start(),
                ),
                "body": body,
                "bodyLine": get_line_number(content, opening_brace + 1),
            }
        )

    return artifacts


def extract_default_module_imports(
    content: str,
) -> dict[str, str]:
    """Map imported module aliases to local module specifiers."""

    imports = {}

    for match in DEFAULT_REQUIRE_PATTERN.finditer(
        content
    ):
        imports[
            match.group(1)
        ] = match.group(2)

    for match in DEFAULT_ES_IMPORT_PATTERN.finditer(
        content
    ):
        imports[
            match.group(1)
        ] = match.group(2)

    return imports


def extract_named_handler_imports(
    content: str,
) -> dict[str, dict]:
    """
    Map a local imported symbol to its source module.

    Supports:
      const { registerUser } = require("./controller")
      import { registerUser } from "./controller"
    """

    imports = {}

    for match in DESTRUCTURED_REQUIRE_PATTERN.finditer(
        content
    ):
        symbols = match.group(1)
        specifier = match.group(2)

        for raw_symbol in symbols.split(","):
            item = raw_symbol.strip()

            if not item:
                continue

            if ":" in item:
                exported, local = (
                    part.strip()
                    for part in item.split(":", 1)
                )
            else:
                exported = item
                local = item

            imports[local] = {
                "specifier": specifier,
                "exportedName": exported,
            }


    for match in NAMED_ES_IMPORT_PATTERN.finditer(
        content
    ):
        symbols = match.group(1)
        specifier = match.group(2)

        for raw_symbol in symbols.split(","):
            item = raw_symbol.strip()

            if not item:
                continue

            parts = re.split(
                r"\s+as\s+",
                item,
                maxsplit=1,
                flags=re.IGNORECASE,
            )

            exported = parts[0].strip()

            if len(parts) == 2:
                local = parts[1].strip()
            else:
                local = exported

            imports[local] = {
                "specifier": specifier,
                "exportedName": exported,
            }

    return imports


# ---------------------------------------------------------
# MAIN PROJECT ANALYSIS FUNCTION
# ---------------------------------------------------------

JS_NON_CODE = re.compile(
    r"""//[^\n]*|/\*[\s\S]*?\*/|'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|`(?:\\.|[^`\\])*`"""
)


def mask_js_literals(text):
    return JS_NON_CODE.sub(lambda match: re.sub(r"[^\n]", " ", match.group()), text)


def call_evidence(function, body, offset, contents):
    file = function["file"]
    line = function["bodyLine"] + body.count("\n", 0, offset)
    return {"file": file, "line": line, "snippet": contents[file].splitlines()[line - 1].strip()}


def analyze_project(
    project_dir: Path,
    files: list[Path] | None = None,
    *, require_comparable_routes=False, backend=None
) -> dict:
    """Analyze project source and resolve supported router mounts."""

    frontend_calls = []

    if files is None:
        files, _ = walk_project(project_dir)

    from project_context import python_index, bundled, resolve, extra_calls
    contents = {}
    excluded_libraries = []
    python_routes, symbols, warnings, frameworks = python_index(project_dir,files,normalize_path)

    for path in sorted(files):

        if not path.is_file():
            continue

        if path.suffix.lower() not in JS_EXTENSIONS:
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

        if bundled(path,content):
            excluded_libraries.append(relative_path)
            continue
        contents[relative_path] = content


    raw_routes_by_file = {}
    imports_by_file = {}
    mounts_by_file = {}

    route_handlers_by_file = {}
    handler_imports_by_file = {}
    module_imports_by_file = {}
    handler_artifacts = []


    exported_clients={}
    for file_name, text in contents.items():
        for declaration in AXIOS_CREATE_PATTERN.finditer(text):
            client=declaration.group(1)
            if not re.search(r"(?:export\s+default\s+|module\.exports\s*=\s*)"+re.escape(client)+r"\b",text):
                continue
            base=AXIOS_BASE_URL_PATTERN.search(declaration["body"])
            variable=re.search(r"baseURL\s*:\s*([\w$.]+)",declaration["body"])
            if base or variable:
                exported_clients[file_name]=(base or variable)[1]
    known_files=set(contents)
    for relative_path, content in contents.items():
        imported={}
        if exported_clients:
            for name,spec in extract_imports(content).items():
                source=resolve_local_module(project_dir,relative_path,spec,known_files)
                if source in exported_clients:
                    imported[name]=exported_clients[source]
        frontend_calls.extend(extra_calls(content, relative_path,
            extract_frontend_calls(content, relative_path), normalize_path,imported))

        raw_routes_by_file[relative_path] = (
            extract_backend_routes(
                content,
                relative_path,
            )
        )

        imports_by_file[relative_path] = (
            extract_imports(content)
        )

        mounts_by_file[relative_path] = (
            extract_router_mounts(content)
        )

        route_handlers_by_file[relative_path] = (
            extract_named_route_handlers(
                content,
                relative_path,
            )
        )

        handler_imports_by_file[relative_path] = (
            extract_named_handler_imports(
                content
            )
        )

        module_imports_by_file[relative_path] = (
            extract_default_module_imports(
                content
            )
        )

        handler_artifacts.extend(
            extract_handler_artifacts(
                content,
                relative_path,
            )
        )


    known_files = set(contents)

    mounted_child_files = set()

    mounted_prefixes_by_file = {}

    resolved_routes = []


    for mount_file, mounts in mounts_by_file.items():

        imports = imports_by_file.get(
            mount_file,
            {},
        )

        for mount in mounts:

            specifier = imports.get(
                mount["routerVar"]
            )

            if not specifier:
                continue

            child_file = resolve_local_module(
                project_dir,
                mount_file,
                specifier,
                known_files,
            )

            if not child_file:
                continue

            child_routes = raw_routes_by_file.get(
                child_file,
                [],
            )

            if not child_routes:
                continue

            mounted_child_files.add(
                child_file
            )

            mounted_prefixes_by_file.setdefault(
                child_file,
                []
            ).append(
                mount["prefix"]
            )

            for child_route in child_routes:

                effective_path = join_route_paths(
                    mount["prefix"],
                    child_route["path"],
                )

                resolved_route = dict(
                    child_route
                )

                resolved_route["originalPath"] = (
                    child_route["path"]
                )

                resolved_route["path"] = (
                    effective_path
                )

                resolved_route["normalizedPath"] = (
                    normalize_path(
                        effective_path
                    )
                )

                resolved_route[
                    "resolvedFromMount"
                ] = True

                resolved_route[
                    "mountPrefix"
                ] = mount["prefix"]

                resolved_route[
                    "mountFile"
                ] = mount_file

                resolved_route[
                    "mountLine"
                ] = mount["line"]

                resolved_routes.append(
                    resolved_route
                )


    backend_routes = []

    for relative_path, routes in raw_routes_by_file.items():

        if relative_path in mounted_child_files:
            continue

        backend_routes.extend(
            routes
        )

    backend_routes.extend(
        resolved_routes
    )


    # -----------------------------------------------------
    # DIGITAL TWIN: ROUTE -> HANDLER
    # -----------------------------------------------------

    relationships = []

    handler_lookup = {
        (
            artifact["file"],
            artifact["name"],
        ): artifact
        for artifact in handler_artifacts
    }


    for route_file, handler_refs in (
        route_handlers_by_file.items()
    ):

        imported_handlers = (
            handler_imports_by_file.get(
                route_file,
                {},
            )
        )

        for reference in handler_refs:

            handler_name = reference["handler"]

            source_file = route_file
            target_name = handler_name

            imported = imported_handlers.get(
                handler_name
            )

            if imported:
                resolved_file = resolve_local_module(
                    project_dir,
                    route_file,
                    imported["specifier"],
                    known_files,
                )

                if resolved_file:
                    source_file = resolved_file
                    target_name = imported[
                        "exportedName"
                    ]


            handler_artifact = handler_lookup.get(
                (
                    source_file,
                    target_name,
                )
            )

            if not handler_artifact:
                continue


            prefixes = (
                mounted_prefixes_by_file.get(
                    route_file
                )
            )

            if prefixes:
                effective_paths = [
                    join_route_paths(
                        prefix,
                        reference["path"],
                    )
                    for prefix in prefixes
                ]
            else:
                effective_paths = [
                    reference["path"]
                ]


            for effective_path in effective_paths:

                relationships.append(
                    {
                        "type": "HANDLED_BY",
                        "confidence": "VERIFIED",

                        "method": reference[
                            "method"
                        ],

                        "path": normalize_path(
                            effective_path
                        ),

                        "routeFile": route_file,
                        "routeLine": reference[
                            "line"
                        ],

                        "handler": (
                            handler_artifact[
                                "name"
                            ]
                        ),

                        "handlerFile": (
                            handler_artifact[
                                "file"
                            ]
                        ),

                        "handlerLine": (
                            handler_artifact[
                                "line"
                            ]
                        ),
                    }
                )


    # -----------------------------------------------------
    # DIGITAL TWIN V0.1
    # Handler -> Service -> Model
    # -----------------------------------------------------

    service_artifacts = []
    model_artifacts = []

    function_lookup = {
        (
            artifact["file"],
            artifact["name"],
        ): artifact
        for artifact in handler_artifacts
    }

    # -----------------------------------------------------
    # Handler / Function -> Service
    #
    # Scan every discovered function independently.
    # A route relationship is NOT required.
    # -----------------------------------------------------

    for function_artifact in handler_artifacts:

        source_file = function_artifact["file"]
        function_name = function_artifact["name"]

        body = function_artifact.get(
            "body",
            "",
        )

        imports = module_imports_by_file.get(
            source_file,
            {},
        )

        named_imports = handler_imports_by_file.get(source_file, {})
        imported_services = [(alias, specifier, None) for alias, specifier in imports.items()]
        imported_services.extend(
            (alias, item["specifier"], item["exportedName"]) for alias, item in named_imports.items()
        )
        for alias, specifier, imported_method in imported_services:

            normalized_specifier = (
                specifier.replace("\\", "/")
            )

            if (
                "/services/" not in normalized_specifier
                and not normalized_specifier.startswith(
                    "../services/"
                )
                and not normalized_specifier.startswith(
                    "./services/"
                )
            ):
                continue

            service_file = resolve_local_module(
                project_dir,
                source_file,
                specifier,
                known_files,
            )

            member = r"\.([A-Za-z_$][\w$]*)" if imported_method is None else ""
            call_pattern = re.compile(r"(?<![\w$.])" + re.escape(alias) + member + r"\s*\(")

            for call in call_pattern.finditer(mask_js_literals(body)):

                service_method = imported_method or call.group(1)

                relationship = {
                    "type": "CALLS_SERVICE",
                    "confidence": "VERIFIED",
                    "from": function_name,
                    "fromFile": source_file,
                    "service": alias,
                    "method": service_method,
                    "serviceFile": service_file,
                    "evidence": call_evidence(function_artifact, body, call.start(), contents),
                }

                if relationship not in relationships:
                    relationships.append(
                        relationship
                    )

                target = function_lookup.get(
                    (
                        service_file,
                        service_method,
                    )
                )

                if (
                    target
                    and target not in service_artifacts
                ):
                    service_artifacts.append(
                        target
                    )


    # -----------------------------------------------------
    # Function / Service -> Model / Persistence
    #
    # Again, scan independently. This allows TraceGap to
    # understand a service file even if no route currently
    # reaches it.
    # -----------------------------------------------------

    persistence_operations = (
        "create",
        "save",
        "insertOne",
        "insertMany",
        "updateOne",
        "updateMany",
        "findOneAndUpdate",
        "deleteOne",
        "deleteMany",
        "find",
        "findOne",
        "findById",
    )


    for function_artifact in handler_artifacts:

        source_file = function_artifact[
            "file"
        ]

        function_name = function_artifact[
            "name"
        ]

        body = function_artifact.get(
            "body",
            "",
        )

        imports = module_imports_by_file.get(
            source_file,
            {},
        )

        for alias, specifier in imports.items():

            normalized_specifier = (
                specifier.replace("\\", "/")
            )

            if (
                "/models/" not in normalized_specifier
                and not normalized_specifier.startswith(
                    "../models/"
                )
                and not normalized_specifier.startswith(
                    "./models/"
                )
            ):
                continue

            model_file = resolve_local_module(
                project_dir,
                source_file,
                specifier,
                known_files,
            )

            if not model_file:
                continue

            operation_pattern = re.compile(
                r"(?<![\w$.])"
                + re.escape(alias)
                + r"\.("
                + "|".join(
                    re.escape(op)
                    for op in persistence_operations
                )
                + r")\s*\("
            )

            for operation_match in (
                operation_pattern.finditer(mask_js_literals(body))
            ):

                operation = (
                    operation_match.group(1)
                )

                relationship = {
                    "type": "PERSISTS_TO",
                    "confidence": "VERIFIED",
                    "from": function_name,
                    "fromFile": source_file,
                    "model": alias,
                    "modelFile": model_file,
                    "operation": operation,
                    "evidence": call_evidence(function_artifact, body, operation_match.start(), contents),
                }

                if relationship not in relationships:
                    relationships.append(
                        relationship
                    )

                model_artifact = {
                    "type": "MODEL",
                    "name": alias,
                    "file": model_file,
                }

                if model_artifact not in model_artifacts:
                    model_artifacts.append(
                        model_artifact
                    )


    from project_context import page_calls
    frontend_calls.extend(page_calls(project_dir,files,python_routes,normalize_path,extract_frontend_calls))
    backend_routes.extend(python_routes)
    handler_artifacts.extend(dict(s,type="FUNCTION") for s in symbols)
    for r in python_routes:
        if r.get("handlerFile"):
            relationships.append(dict(type="HANDLED_BY",routeFile=r["file"],routeLine=r["line"],
                method=r["method"],path=r["normalizedPath"],handlerFile=r["handlerFile"],handler=r["handler"]))

    comparable = [r for r in backend_routes if r["method"] != "UNKNOWN"]
    resolve(frontend_calls, backend_routes, normalize_path)
    known_paths={r["normalizedPath"] for r in comparable}
    for call in frontend_calls:
        if call["scope"]=="LOCAL" and (not comparable and require_comparable_routes or
                python_routes and call["normalizedPath"] not in known_paths):
            call.update(scope="UNRESOLVED",reason="No comparable route. The method, server or router prefix may be outside coverage.")
    comparison = compare_calls_and_routes(frontend_calls, comparable)

    if require_comparable_routes and (not comparable or backend not in (None,"Express") and not python_routes):
        comparison.update(matches=[], matched=0, mismatched=0, findings=[])

    hollow_findings = detect_hollow_implementations(
        contents,
        starting_index=len(
            comparison["findings"]
        ) + 1,
    )

    comparison["findings"].extend(
        hollow_findings
    )


    return {
        "pythonSymbols":symbols, "pythonFrameworks":frameworks,
        "skippedLibraries":excluded_libraries, "pythonParseWarnings":warnings,
        "digitalTwin": build_twin(contents, frontend_calls, backend_routes, handler_artifacts,
                                  relationships, comparison["matches"],
                                  {(ref["file"], ref["line"], ref["method"], ref["path"])
                                   for refs in route_handlers_by_file.values() for ref in refs}),
        "frontendCalls": frontend_calls,
        "backendRoutes": backend_routes,

        "frontendCallCount": len(
            frontend_calls
        ),

        "backendRouteCount": len(
            backend_routes
        ),

        "matched": comparison["matched"],

        "mismatched": comparison[
            "mismatched"
        ],

        "findings": comparison[
            "findings"
        ],

        "matches": comparison[
            "matches"
        ],

        "externalRequests": comparison[
            "externalRequests"
        ],

        "externalRequestCount": len(
            comparison[
                "externalRequests"
            ]
        ),

        "unresolvedRequests": comparison[
            "unresolvedRequests"
        ],

        "unresolvedRequestCount": len(
            comparison[
                "unresolvedRequests"
            ]
        ),

        "resolvedMountedRouteCount": len(
            resolved_routes
        ),

        "handlerArtifacts": handler_artifacts,

        "handlerArtifactCount": len(
            handler_artifacts
        ),

        "relationships": relationships,

        "relationshipCount": len(
            relationships
        ),

        "serviceArtifacts": service_artifacts,

        "serviceArtifactCount": len(
            service_artifacts
        ),

        "modelArtifacts": model_artifacts,

        "modelArtifactCount": len(
            model_artifacts
        ),
    }
