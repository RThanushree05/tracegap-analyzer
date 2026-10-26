import re
from difflib import SequenceMatcher
from pathlib import Path, PurePosixPath


# Files currently supported by our first analyzer
JS_EXTENSIONS = {
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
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


def normalize_path(path: str) -> str:

    path = path.strip()

    # Remove query string
    path = path.split("?")[0]

    # Remove fragment
    path = path.split("#")[0]

    # Ensure a leading slash
    if (
        path
        and not path.startswith("/")
        and not path.startswith("http")
    ):
        path = "/" + path

    # Remove trailing slash
    if (
        len(path) > 1
        and path.endswith("/")
    ):
        path = path[:-1]

    return path.lower()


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
            }
        )

    return calls


# ---------------------------------------------------------
# BACKEND ROUTE EXTRACTION
# ---------------------------------------------------------
COMMONJS_IMPORT_PATTERN = re.compile(
    r"""
    (?:const|let|var)\s+
    ([A-Za-z_$][A-Za-z0-9_$]*)
    \s*=\s*
    require\(
        \s*["']([^"']+)["']\s*
    \)
    """,
    re.VERBOSE,
)


ES_IMPORT_PATTERN = re.compile(
    r"""
    import\s+
    ([A-Za-z_$][A-Za-z0-9_$]*)
    \s+from\s+
    ["']([^"']+)["']
    """,
    re.VERBOSE,
)


ROUTER_MOUNT_PATTERN = re.compile(
    r"""
    (?:app|router)\.use
    \(
        \s*["']([^"']*)["']
        \s*,\s*
        ([A-Za-z_$][A-Za-z0-9_$]*)
    """,
    re.VERBOSE,
)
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
    matched = 0

    for request in frontend_calls:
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
                    "category": "HTTP_METHOD_MISMATCH",
                    "severity": "HIGH",
                    "status": "VERIFIED_MISMATCH",
                    "message": "The API path exists, but the frontend and backend use different HTTP methods.",
                    "frontend": request,
                    "backend": method_mismatch,
                }
            )
            continue

        related = find_related_route(request, backend_routes)

        finding = {
            "category": "API_ROUTE_MISMATCH",
            "severity": "HIGH",
            "status": "VERIFIED_MISMATCH",
            "message": "The frontend makes an API request for which no exact backend route was discovered.",
            "frontend": request,
            "possibleRelatedRoute": related,
        }

        findings.append(finding)

    return {
        "matched": matched,
        "mismatched": len(findings),
        "findings": findings,
    }


# ---------------------------------------------------------
# MAIN PROJECT ANALYSIS FUNCTION
# ---------------------------------------------------------

def analyze_project(
    project_dir: Path
) -> dict:

    frontend_calls = []
    backend_routes = []

    for path in project_dir.rglob("*"):

        if not path.is_file():
            continue

        relative_parts = (
            path
            .relative_to(project_dir)
            .parts
        )

        if (
            "__MACOSX" in relative_parts
            or path.name.startswith("._")
        ):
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
    }