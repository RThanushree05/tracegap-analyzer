"""Prepare narrowly scoped request edits and verify using static analysis."""
from difflib import unified_diff
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from analyzer import analyze_project


def edits(scan, finding):
    if scan.result["analysis"].get("pythonFrameworks"):
        return {}
    call = finding.get("frontend", {})
    if call.get("resolution"):
        return {}
    file = call.get("file")
    source = scan.sources.get(file)
    if finding["ruleId"] not in {"API-001", "API-002"} or not source or call.get("scope") != "LOCAL":
        return {}
    path, method = call["path"], call["method"]
    line = call["line"]
    lines = source.decode("utf-8", errors="replace").splitlines(keepends=True)
    original = lines[line - 1]
    pattern = re.compile(r"(?P<client>\baxios\.)(?P<method>" + re.escape(method.lower()) +
                         r")(?P<opening>\s*\(\s*)(?P<quote>['\"])" + re.escape(path) + r"(?P=quote)")
    matches = list(pattern.finditer(original))
    if len(matches) != 1:
        return {}
    match = matches[0]
    related = finding.get("backend") or (finding.get("possibleRelatedRoute") or {}).get("route")
    if not related:
        return {}
    options = {}
    for route in scan.result["analysis"]["digitalTwin"]["artifacts"]:
        if route["type"] != "BACKEND_ROUTE":
            continue
        if (route["file"], route["line"], route["method"], route["path"]) != (
            related["file"], related["line"], related["method"], related["path"]
        ):
            continue
        if not re.fullmatch(r"/[A-Za-z0-9/_-]*", route["path"]):
            continue
        # Method changes with incompatible axios signatures are excluded.
        if {method, route["method"]} & {"GET", "DELETE", "HEAD", "OPTIONS"} and method != route["method"]:
            continue
        replacement = ("axios." + route["method"].lower() + match["opening"] + match["quote"]
                       + route["path"] + match["quote"])
        updated = original[:match.start()] + replacement + original[match.end():]
        options[route["id"]] = {"file": file, "line": line, "before": original, "after": updated,
                                "method": route["method"], "path": route["path"]}
    return options


def patch(candidate):
    file = candidate["file"]
    return "".join(unified_diff([candidate["before"]], [candidate["after"]],
                                fromfile=f"a/{file}", tofile=f"b/{file}")).replace(
        "@@ -1 +1 @@", f'@@ -{candidate["line"]} +{candidate["line"]} @@', 1)


def verify(scan, candidate):
    file, line = candidate["file"], candidate["line"]
    with TemporaryDirectory(prefix="tracegap_verify_") as directory:
        root = Path(directory)
        for name, source in scan.sources.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(source)
        path = root / file
        lines = path.read_bytes().decode("utf-8", errors="replace").splitlines(keepends=True)
        if lines[line - 1] != candidate["before"]:
            return "UNRESOLVED"
        lines[line - 1] = candidate["after"]
        path.write_bytes("".join(lines).encode())
        result = analyze_project(root)

    if any(item.get("frontend", {}).get("file") == file
           and item["frontend"]["line"] == line for item in result["findings"]):
        return "STILL_FAILING"
    twin = result["digitalTwin"]
    request_ids = {
        item["id"] for item in twin["artifacts"]
        if item["type"] == "FRONTEND_REQUEST" and item["file"] == file and item["line"] == line
        and item["method"] == candidate["method"] and item["path"] == candidate["path"]
    }
    if any(link["type"] == "ROUTES_TO" and link["sourceId"] in request_ids
           and link["confidence"] == "VERIFIED" for link in twin["relationships"]):
        return "STRUCTURALLY_RESOLVED"
    return "UNRESOLVED"
