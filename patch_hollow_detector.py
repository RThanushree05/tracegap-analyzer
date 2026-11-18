from pathlib import Path

path = Path("analyzer.py")
text = path.read_text()

Path("analyzer.py.before-mock001").write_text(text)

# ---------------------------------------------------------
# 1. Add MOCK-001 rule ID
# ---------------------------------------------------------

if '"POSSIBLE_HOLLOW_IMPLEMENTATION": "MOCK-001"' not in text:
    text = text.replace(
        '"HTTP_METHOD_MISMATCH": "API-002",',
        '"HTTP_METHOD_MISMATCH": "API-002",\n'
        '    "POSSIBLE_HOLLOW_IMPLEMENTATION": "MOCK-001",',
        1,
    )


# ---------------------------------------------------------
# 2. Add handler regex
# ---------------------------------------------------------

if "EXPRESS_INLINE_HANDLER_PATTERN = re.compile(" not in text:

    marker = (
        "# ---------------------------------------------------------\n"
        "# HELPER FUNCTIONS\n"
        "# ---------------------------------------------------------"
    )

    pattern = r'''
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


'''

    if marker not in text:
        raise SystemExit("ERROR: helper marker not found.")

    text = text.replace(
        marker,
        pattern + marker,
        1,
    )


# ---------------------------------------------------------
# 3. Add hollow implementation detector
# ---------------------------------------------------------

if "def detect_hollow_implementations(" not in text:

    marker = (
        "# ---------------------------------------------------------\n"
        "# MAIN PROJECT ANALYSIS FUNCTION\n"
        "# ---------------------------------------------------------"
    )

    function = '''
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


'''

    if marker not in text:
        raise SystemExit(
            "ERROR: analyze_project marker not found."
        )

    text = text.replace(
        marker,
        function + marker,
        1,
    )


# ---------------------------------------------------------
# 4. Run MOCK-001 from analyze_project
# ---------------------------------------------------------

old = '''    comparison = compare_calls_and_routes(
        frontend_calls,
        backend_routes,
    )
'''

new = '''    comparison = compare_calls_and_routes(
        frontend_calls,
        backend_routes,
    )

    hollow_findings = detect_hollow_implementations(
        contents,
        starting_index=len(
            comparison["findings"]
        ) + 1,
    )

    comparison["findings"].extend(
        hollow_findings
    )
'''

if "hollow_findings = detect_hollow_implementations(" not in text:

    if old not in text:
        raise SystemExit(
            "ERROR: comparison block not found."
        )

    text = text.replace(
        old,
        new,
        1,
    )


# ---------------------------------------------------------
# 5. Mark MOCK-001 implemented in capabilities
# ---------------------------------------------------------

text = text.replace(
    '{"id": "MOCK-001", "name": "Hard-coded or simulated implementation", "status": "planned"}',
    '{"id": "MOCK-001", "name": "Possible hollow implementation", "status": "implemented"}',
)

path.write_text(text)

print("MOCK-001 hollow implementation detector added.")
print("Backup: analyzer.py.before-mock001")
