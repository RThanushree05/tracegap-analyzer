from pathlib import Path

path = Path("analyzer.py")
text = path.read_text()

Path(
    "analyzer.py.before-independent-layer-fix"
).write_text(text)

start_marker = '''    handled_functions = {
'''

end_marker = '''    comparison = compare_calls_and_routes(
'''

start = text.find(start_marker)
end = text.find(end_marker, start)

if start == -1 or end == -1:
    raise SystemExit(
        "ERROR: Could not locate Digital Twin service/model block."
    )

replacement = '''    # -----------------------------------------------------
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

        for alias, specifier in imports.items():

            normalized_specifier = (
                specifier.replace("\\\\", "/")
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
                    "from": function_name,
                    "fromFile": source_file,
                    "service": alias,
                    "method": service_method,
                    "serviceFile": service_file,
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
                source_file,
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

                relationship = {
                    "type": "PERSISTS_TO",
                    "confidence": "VERIFIED",
                    "from": function_name,
                    "fromFile": source_file,
                    "model": alias,
                    "modelFile": model_file,
                    "operation": operation,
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


'''

text = (
    text[:start]
    + replacement
    + text[end:]
)

path.write_text(text)

print("Digital Twin independent layer discovery fixed.")
print(
    "Backup: analyzer.py.before-independent-layer-fix"
)
