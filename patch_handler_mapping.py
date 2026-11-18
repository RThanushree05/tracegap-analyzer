from pathlib import Path

path = Path("analyzer.py")
text = path.read_text()

Path("analyzer.py.before-handler-mapping").write_text(text)


# ---------------------------------------------------------
# 1. Add handler-related regex patterns
# ---------------------------------------------------------

if "NAMED_ROUTE_HANDLER_PATTERN = re.compile(" not in text:

    marker = (
        "# ---------------------------------------------------------\n"
        "# HELPER FUNCTIONS\n"
        "# ---------------------------------------------------------"
    )

    patterns = r'''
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


'''

    if marker not in text:
        raise SystemExit("ERROR: helper marker not found")

    text = text.replace(
        marker,
        patterns + marker,
        1,
    )


# ---------------------------------------------------------
# 2. Add handler extraction helpers
# ---------------------------------------------------------

if "def extract_named_route_handlers(" not in text:

    marker = (
        "# ---------------------------------------------------------\n"
        "# MAIN PROJECT ANALYSIS FUNCTION\n"
        "# ---------------------------------------------------------"
    )

    helpers = '''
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


def extract_handler_artifacts(
    content: str,
    file_path: str,
) -> list[dict]:
    """Extract named function declarations."""

    artifacts = []

    for match in FUNCTION_DECLARATION_PATTERN.finditer(
        content
    ):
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
            }
        )

    return artifacts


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
                r"\\s+as\\s+",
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


'''

    if marker not in text:
        raise SystemExit(
            "ERROR: analyze_project marker not found"
        )

    text = text.replace(
        marker,
        helpers + marker,
        1,
    )


# ---------------------------------------------------------
# 3. Add new collections inside analyze_project()
# ---------------------------------------------------------

old = '''    raw_routes_by_file = {}
    imports_by_file = {}
    mounts_by_file = {}
'''

new = '''    raw_routes_by_file = {}
    imports_by_file = {}
    mounts_by_file = {}

    route_handlers_by_file = {}
    handler_imports_by_file = {}
    handler_artifacts = []
'''

if old not in text:
    raise SystemExit(
        "ERROR: analyzer collection block not found"
    )

text = text.replace(old, new, 1)


# ---------------------------------------------------------
# 4. Extract handler information during file pass
# ---------------------------------------------------------

old = '''        mounts_by_file[relative_path] = (
            extract_router_mounts(content)
        )
'''

new = '''        mounts_by_file[relative_path] = (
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

        handler_artifacts.extend(
            extract_handler_artifacts(
                content,
                relative_path,
            )
        )
'''

if old not in text:
    raise SystemExit(
        "ERROR: mount extraction block not found"
    )

text = text.replace(old, new, 1)


# ---------------------------------------------------------
# 5. Track effective mount prefixes
# ---------------------------------------------------------

old = '''    mounted_child_files = set()

    resolved_routes = []
'''

new = '''    mounted_child_files = set()

    mounted_prefixes_by_file = {}

    resolved_routes = []
'''

if old not in text:
    raise SystemExit(
        "ERROR: mounted child initialization not found"
    )

text = text.replace(old, new, 1)


old = '''            mounted_child_files.add(
                child_file
            )

            for child_route in child_routes:
'''

new = '''            mounted_child_files.add(
                child_file
            )

            mounted_prefixes_by_file.setdefault(
                child_file,
                []
            ).append(
                mount["prefix"]
            )

            for child_route in child_routes:
'''

if old not in text:
    raise SystemExit(
        "ERROR: mounted child block not found"
    )

text = text.replace(old, new, 1)


# ---------------------------------------------------------
# 6. Build HANDLED_BY relationships
# ---------------------------------------------------------

marker = '''    comparison = compare_calls_and_routes(
        frontend_calls,
        backend_routes,
    )
'''

relationship_code = '''    # -----------------------------------------------------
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


''' + marker

if marker not in text:
    raise SystemExit(
        "ERROR: comparison marker not found"
    )

text = text.replace(
    marker,
    relationship_code,
    1,
)


# ---------------------------------------------------------
# 7. Expose artifacts + relationships in analysis result
# ---------------------------------------------------------

old = '''        "resolvedMountedRouteCount": len(
            resolved_routes
        ),
    }
'''

new = '''        "resolvedMountedRouteCount": len(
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
    }
'''

if old not in text:
    raise SystemExit(
        "ERROR: final return block not found"
    )

text = text.replace(old, new, 1)


# ---------------------------------------------------------
# 8. Add capability
# ---------------------------------------------------------

needle = (
    '{"name": "Express route extraction '
    '(app.* and router.*)", '
    '"status": "implemented"},'
)

replacement = (
    needle
    + '\n        '
    + '{"name": "Named Express route-to-handler '
      'resolution", "status": "implemented"},'
)

if (
    "Named Express route-to-handler resolution"
    not in text
    and needle in text
):
    text = text.replace(
        needle,
        replacement,
        1,
    )


path.write_text(text)

print("Route -> Handler mapping added.")
print("Backup: analyzer.py.before-handler-mapping")
