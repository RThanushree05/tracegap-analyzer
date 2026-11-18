from pathlib import Path
import re

path = Path("analyzer.py")
text = path.read_text()

Path("analyzer.py.before-digital-twin-v01").write_text(text)


# ---------------------------------------------------------
# Module import patterns
# ---------------------------------------------------------

if "DEFAULT_REQUIRE_PATTERN = re.compile(" not in text:

    marker = (
        "# ---------------------------------------------------------\n"
        "# HELPER FUNCTIONS\n"
        "# ---------------------------------------------------------"
    )

    patterns = r'''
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


'''

    text = text.replace(
        marker,
        patterns + marker,
        1,
    )


# ---------------------------------------------------------
# Replace function-artifact extraction so functions
# contain their body
# ---------------------------------------------------------

start = text.find("def extract_handler_artifacts(")
end = text.find(
    "def extract_named_handler_imports(",
    start,
)

if start == -1 or end == -1:
    raise SystemExit(
        "ERROR: handler artifact functions not found."
    )

replacement = '''def find_matching_brace(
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

    for match in FUNCTION_HEADER_PATTERN.finditer(
        content
    ):
        opening_brace = content.find(
            "{",
            match.start(),
            match.end(),
        )

        if opening_brace == -1:
            continue

        closing_brace = find_matching_brace(
            content,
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


'''

text = (
    text[:start]
    + replacement
    + text[end:]
)


# ---------------------------------------------------------
# Add module import collection
# ---------------------------------------------------------

old = '''    route_handlers_by_file = {}
    handler_imports_by_file = {}
    handler_artifacts = []
'''

new = '''    route_handlers_by_file = {}
    handler_imports_by_file = {}
    module_imports_by_file = {}
    handler_artifacts = []
'''

if old not in text:
    raise SystemExit(
        "ERROR: handler collection block not found."
    )

text = text.replace(old, new, 1)


old = '''        handler_imports_by_file[relative_path] = (
            extract_named_handler_imports(
                content
            )
        )

        handler_artifacts.extend(
'''

new = '''        handler_imports_by_file[relative_path] = (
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
'''

if old not in text:
    raise SystemExit(
        "ERROR: handler import extraction block not found."
    )

text = text.replace(old, new, 1)


# ---------------------------------------------------------
# Insert service/model relationship building before
# deterministic comparison
# ---------------------------------------------------------

marker = '''    comparison = compare_calls_and_routes(
        frontend_calls,
        backend_routes,
    )
'''

if marker not in text:
    raise SystemExit(
        "ERROR: comparison marker not found."
    )

digital_twin = '''    # -----------------------------------------------------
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

    handled_functions = {
        (
            relation["handlerFile"],
            relation["handler"],
        )
        for relation in relationships
        if relation["type"] == "HANDLED_BY"
    }


    # Handler -> Service
    for handler_file, handler_name in handled_functions:

        handler_artifact = function_lookup.get(
            (
                handler_file,
                handler_name,
            )
        )

        if not handler_artifact:
            continue

        body = handler_artifact.get(
            "body",
            "",
        )

        imports = module_imports_by_file.get(
            handler_file,
            {},
        )

        for alias, specifier in imports.items():

            if (
                "/services/" not in specifier
                and not specifier.startswith(
                    "../services/"
                )
                and not specifier.startswith(
                    "./services/"
                )
            ):
                continue

            service_file = resolve_local_module(
                project_dir,
                handler_file,
                specifier,
                known_files,
            )

            if not service_file:
                continue

            call_pattern = re.compile(
                r"\\b"
                + re.escape(alias)
                + r"\\.([A-Za-z_$][\\w$]*)\\s*\\("
            )

            for call in call_pattern.finditer(body):

                service_method = call.group(1)

                relationship = {
                    "type": "CALLS_SERVICE",
                    "confidence": "VERIFIED",
                    "from": handler_name,
                    "fromFile": handler_file,
                    "service": alias,
                    "method": service_method,
                    "serviceFile": service_file,
                }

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


    # Service -> Model / Persistence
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


    for service_artifact in service_artifacts:

        service_file = service_artifact[
            "file"
        ]

        service_name = service_artifact[
            "name"
        ]

        body = service_artifact.get(
            "body",
            "",
        )

        imports = module_imports_by_file.get(
            service_file,
            {},
        )

        for alias, specifier in imports.items():

            normalized_specifier = (
                specifier.replace("\\\\", "/")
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
                service_file,
                specifier,
                known_files,
            )

            if not model_file:
                continue

            operation_pattern = re.compile(
                r"\\b"
                + re.escape(alias)
                + r"\\.("
                + "|".join(
                    re.escape(op)
                    for op in persistence_operations
                )
                + r")\\s*\\("
            )

            for operation_match in (
                operation_pattern.finditer(body)
            ):

                operation = (
                    operation_match.group(1)
                )

                relationships.append(
                    {
                        "type": "PERSISTS_TO",
                        "confidence": "VERIFIED",
                        "from": service_name,
                        "fromFile": service_file,
                        "model": alias,
                        "modelFile": model_file,
                        "operation": operation,
                    }
                )

                model_artifact = {
                    "type": "MODEL",
                    "name": alias,
                    "file": model_file,
                }

                if (
                    model_artifact
                    not in model_artifacts
                ):
                    model_artifacts.append(
                        model_artifact
                    )


''' + marker

text = text.replace(
    marker,
    digital_twin,
    1,
)


# ---------------------------------------------------------
# Expose Digital Twin artifacts
# ---------------------------------------------------------

old = '''        "relationshipCount": len(
            relationships
        ),
    }
'''

new = '''        "relationshipCount": len(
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
'''

if old not in text:
    raise SystemExit(
        "ERROR: return relationship block not found."
    )

text = text.replace(old, new, 1)


path.write_text(text)

print("Digital Twin V0.1 service/model mapping added.")
print("Backup: analyzer.py.before-digital-twin-v01")
