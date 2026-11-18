from pathlib import Path

path = Path("analyzer.py")
text = path.read_text()

Path("analyzer.py.before-canonical-findings").write_text(text)

start = text.find("def compare_calls_and_routes(")

end = text.find(
    "# ---------------------------------------------------------\n"
    "# MAIN PROJECT ANALYSIS FUNCTION",
    start,
)

if start == -1 or end == -1:
    raise SystemExit(
        "ERROR: Could not locate compare_calls_and_routes()."
    )

replacement = '''def make_evidence(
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


'''

text = (
    text[:start]
    + replacement
    + text[end:]
)

path.write_text(text)

print("Canonical finding/evidence model added.")
print("Backup: analyzer.py.before-canonical-findings")
