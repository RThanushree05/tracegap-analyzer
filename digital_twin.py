"""Build the evidence graph from application-owned analyzer output."""
from collections import Counter, defaultdict


def build_twin(contents, calls, routes, functions, links, matches, handler_refs):
    artifacts, relationships = {}, []
    route_lookup = defaultdict(list)
    matched_calls = {id(pair["frontend"]) for pair in matches}
    sources = defaultdict(list)

    def node(kind, file, line=None, name=None, **extra):
        key = (kind, file, line, name)
        if key not in artifacts:
            artifacts[key] = {
                "id": f"A-{len(artifacts) + 1:03d}", "type": kind,
                "file": file, "line": line, "name": name, **extra,
            }
        return artifacts[key]["id"]

    def edge(kind, source, target, evidence, confidence=None):
        item = {
            "type": kind, "sourceId": source, "targetId": target,
            "confidence": confidence or ("VERIFIED" if target else "UNRESOLVED"),
            "evidence": evidence,
        }
        if item not in relationships:
            relationships.append(item)

    def endpoint(kind, item):
        return node(kind, item["file"], item["line"],
                    f'{item["method"]} {item["path"]}',
                    **{key: item.get(key) for key in ("method", "path", "scope", "snippet")})

    def function(item, kind):
        return node(kind, item["file"], item["line"], item["name"], snippet=item["snippet"])

    service_keys = {(x["serviceFile"], x["method"]) for x in links if x["type"] == "CALLS_SERVICE"}
    for item in functions:
        key = (item["file"], item["name"])
        sources[key].append(function(item, "SERVICE" if key in service_keys else "FUNCTION"))

    def unique(file, name):
        ids = set(sources[file, name])
        return next(iter(ids)) if len(ids) == 1 else None

    for route in routes:
        endpoint("BACKEND_ROUTE", route)
        route_lookup[route["method"], route["normalizedPath"]].append(route)

    for call in calls:
        request = endpoint("FRONTEND_REQUEST", call)
        file = node("FRONTEND_SOURCE", call["file"], name=call["file"].rsplit("/", 1)[-1])
        edge("CALLS", file, request, call)
        candidates = route_lookup[call["method"], call["normalizedPath"]]
        if call.get("scope") != "EXTERNAL":
            matched = id(call) in matched_calls
            target = endpoint("BACKEND_ROUTE", candidates[0]) if matched and len(candidates) == 1 else None
            edge("ROUTES_TO", request, target, call)

    for link in links:
        kind = link["type"]
        if kind == "HANDLED_BY":
            for route in routes:
                if (route["file"], route["line"], route["method"], route["normalizedPath"]) == (
                    link["routeFile"], link["routeLine"], link["method"], link["path"]
                ):
                    edge(kind, endpoint("BACKEND_ROUTE", route),
                         unique(link["handlerFile"], link["handler"]), route)
            continue
        source = unique(link["fromFile"], link["from"])
        if not source:
            continue
        evidence = link.get("evidence", {})
        if kind == "CALLS_SERVICE":
            edge(kind, source, unique(link["serviceFile"], link["method"]), evidence)
        else:
            lines = contents[link["modelFile"]].splitlines()
            line, snippet = next(((i, s.strip()) for i, s in enumerate(lines, 1) if s.strip()), (None, None))
            model = node("MODEL", link["modelFile"], line, link["modelFile"].rsplit("/", 1)[-1], snippet=snippet)
            edge(kind, source, model, evidence)

    handled = {link["sourceId"] for link in relationships if link["type"] == "HANDLED_BY"}
    for route in routes:
        route_id = endpoint("BACKEND_ROUTE", route)
        reference = (route["file"], route["line"], route["method"], route.get("originalPath", route["path"]))
        if reference in handler_refs and route_id not in handled:
            edge("HANDLED_BY", route_id, None, route)

    adjacency = defaultdict(list)
    for link in relationships:
        if link["confidence"] == "VERIFIED":
            adjacency[link["sourceId"], link["type"]].append(link["targetId"])
    def reaches_model(request):
        reached = {request}
        for kind in ("ROUTES_TO", "HANDLED_BY", "CALLS_SERVICE", "PERSISTS_TO"):
            reached = {target for source in reached for target in adjacency.get((source, kind), [])}
        return bool(reached)

    complete_chains = sum(reaches_model(request) for (source, kind), targets in adjacency.items()
                          if kind == "CALLS" for request in targets)
    return {
        "artifacts": list(artifacts.values()), "relationships": relationships,
        "stats": {"artifacts": len(artifacts), "relationships": len(relationships),
                  "unresolved": sum(x["targetId"] is None for x in relationships),
                  "completeChains": complete_chains,
                  "relationshipTypes": dict(Counter(x["type"] for x in relationships))},
    }
