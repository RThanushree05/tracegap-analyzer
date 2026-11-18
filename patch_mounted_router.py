from pathlib import Path
import re

path = Path("analyzer.py")

if not path.exists():
    raise SystemExit("ERROR: analyzer.py not found. Run this from the project root.")

text = path.read_text()

backup = Path("analyzer.py.before-mounted-router")
backup.write_text(text)

# ---------------------------------------------------------
# 1. Ensure frontend requests have scope
# ---------------------------------------------------------

start = text.find("def extract_frontend_calls(")
end = text.find(
    "# ---------------------------------------------------------\n"
    "# BACKEND ROUTE EXTRACTION",
    start,
)

if start == -1 or end == -1:
    raise SystemExit("ERROR: Could not find extract_frontend_calls().")

frontend = text[start:end]

frontend = frontend.replace(
    '"path": path,\n'
    '                "normalizedPath": normalize_path(path),',
    '"path": path,\n'
    '                "scope": classify_request_path(path),\n'
    '                "normalizedPath": normalize_path(path),'
)

text = text[:start] + frontend + text[end:]


# ---------------------------------------------------------
# 2. Add import + router mount regex patterns
# ---------------------------------------------------------

if "COMMONJS_IMPORT_PATTERN = re.compile(" not in text:

    marker = (
        "# ---------------------------------------------------------\n"
        "# HELPER FUNCTIONS\n"
        "# ---------------------------------------------------------"
    )

    patterns = r'''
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


'''

    text = text.replace(
        marker,
        patterns + marker,
        1,
    )


# ---------------------------------------------------------
# 3. Add mounted-router helper functions
# ---------------------------------------------------------

if "def join_route_paths(" not in text:

    marker = (
        "# ---------------------------------------------------------\n"
        "# FIND POSSIBLY RELATED BACKEND ROUTE\n"
        "# ---------------------------------------------------------"
    )

    helpers = '''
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


'''

    text = text.replace(
        marker,
        helpers + marker,
        1,
    )


# ---------------------------------------------------------
# 4. Replace analyze_project with multi-pass resolution
# ---------------------------------------------------------

match = re.search(
    r"^def analyze_project\(.*\Z",
    text,
    flags=re.MULTILINE | re.DOTALL,
)

if not match:
    raise SystemExit(
        "ERROR: Could not find analyze_project()."
    )

new_analyze = '''def analyze_project(
    project_dir: Path,
    files: list[Path] | None = None
) -> dict:
    """Analyze project source and resolve supported router mounts."""

    frontend_calls = []

    if files is None:
        files, _ = walk_project(project_dir)

    contents = {}

    for path in files:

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

        contents[relative_path] = content


    raw_routes_by_file = {}
    imports_by_file = {}
    mounts_by_file = {}


    for relative_path, content in contents.items():

        frontend_calls.extend(
            extract_frontend_calls(
                content,
                relative_path,
            )
        )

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


    known_files = set(contents)

    mounted_child_files = set()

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


    comparison = compare_calls_and_routes(
        frontend_calls,
        backend_routes,
    )


    return {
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
    }
'''

text = (
    text[:match.start()]
    + new_analyze
)


# ---------------------------------------------------------
# 5. Update capability status
# ---------------------------------------------------------

text = text.replace(
    '{"name": "Mounted router resolution (app.use prefix + router path)", "status": "planned"}',
    '{"name": "Mounted router resolution (app.use prefix + router path)", "status": "implemented"}',
)

text = text.replace(
    '{"name": "Path parameter normalization (:id and ${id})", "status": "planned"}',
    '{"name": "Path parameter normalization (:id and ${id})", "status": "implemented"}',
)


path.write_text(text)

print("Mounted-router patch applied successfully.")
print("Backup: analyzer.py.before-mounted-router")
