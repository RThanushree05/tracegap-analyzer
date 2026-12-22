"""Retrieve scan-local evidence by source location, graph traversal and optional embeddings."""
from collections import defaultdict
from math import hypot
import re

from ai_service import AIError

STOP_WORDS = set("a an and are as at be by can does for from how i in is it of on or the this to what when where which who why with".split())

LIMITATIONS = "Static JS/TS patterns and selected Python declarations only. UNKNOWN means the HTTP method was not established. Never infer model performance. Runtime behavior and database effects were not observed."


def terms(text):
    return set(re.findall(r"[a-z0-9]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", text).lower())) - STOP_WORDS


def retrieve(scan, query, provider=None, finding=None):
    twin = scan.result["analysis"]["digitalTwin"]
    artifacts = {item["id"]: item for item in twin["artifacts"]}
    analysis = scan.result["analysis"]
    links = defaultdict(list)
    for link in twin["relationships"]:
        if link["targetId"]:
            links[link["sourceId"]].append((link["targetId"], link))
            links[link["targetId"]].append((link["sourceId"], link))

    query_terms = terms(query)
    docs = []
    if not finding and query_terms & {"overview","architecture","application","project","structure"}:
        docs=scan.result.get("documentation",[])[:2]
    exact = list(finding["evidence"]) if finding else []
    if not finding:
        rank = sorted(scan.result["analysis"]["findings"],
                      key=lambda item: -len(query_terms & terms(str(item))))
        for item in rank[:3]:
            if query_terms & terms(str(item)):
                exact.extend(item["evidence"])

    evidence = []
    locations = set()

    def add(item, channel):
        key = (item.get("file"), item.get("line"), item.get("method"), item.get("path"))
        if key not in locations and len(evidence) < 24:
            locations.add(key)
            entry = {key: value[:650] if isinstance(value, str) else value for key, value in item.items()}
            evidence.append({**entry, "citation": f"E{len(evidence) + 1}", "retrieval": channel})

    if not finding and (query_terms & {"architecture","structure","project","overview","application","issues","system"}):
        for issue in analysis["findings"][:3]:
            exact.extend(issue["evidence"][:1])
        seen_files=set()
        for item in [*analysis["backendRoutes"][:15],*analysis.get("pythonSymbols",[]),*analysis["frontendCalls"]]:
            if item["file"] not in seen_files:
                exact.append(item)
                seen_files.add(item["file"])
            if len(exact)>=8:
                break
    for item in docs:
        add(item,"documentation")
    for item in exact[:8]:
        add(item, "exact")
    positions = {(item["file"], item["line"]) for item in exact}
    seeds = [item["id"] for item in artifacts.values() if (item["file"], item["line"]) in positions]
    if query:
        tokens = query_terms
        ranked = sorted(artifacts, key=lambda key: -len(tokens & terms(str(artifacts[key]))))
        for key in ranked[:5]:
            if tokens & terms(str(artifacts[key])):
                seeds.append(key)
    semantic = "unavailable"
    if provider and provider.embedding and query and artifacts:
        # Stable sample across files so a single library cannot fill the index.
        counts=defaultdict(int)
        def priority(a):
            counts[a["file"]]+=1
            return (counts[a["file"]],a["type"] not in {"PYTHON_SYMBOL","BACKEND_ROUTE","FRONTEND_REQUEST"})
        candidates = sorted(artifacts.values(),key=priority)[:40]
        try:
            if scan.embeddings is None:
                scan.embeddings = provider.embed([str(item)[:900] for item in candidates])
            vector, = provider.embed([query[:1000]])
            def similarity(pair):
                other = pair[1]
                return sum(a*b for a, b in zip(vector, other, strict=True)) / (hypot(*vector) * hypot(*other) or 1)
            for item, _ in sorted(zip(candidates, scan.embeddings, strict=True), key=similarity, reverse=True)[:3]:
                add(item, "semantic")
                seeds.append(item["id"])
            semantic = "used"
        except (AIError, ValueError):
            semantic = "failed"

    selected = {}
    relationships = []
    queue = list(dict.fromkeys(seeds))
    for key in queue:
        if key in selected or len(selected) >= 16:
            continue
        selected[key] = artifacts[key]
        add(artifacts[key], "graph")
        for neighbor, link in links[key]:
            queue.append(neighbor)
            if link not in relationships:
                relationships.append(link)
    return {
        "overview": {"project":scan.result["projectName"],"assessment":scan.result.get("assessment"),
                     "languages":scan.result.get("languages"),"frameworks":analysis.get("pythonFrameworks"),
                     "backend":scan.result.get("compatibility",{}).get("backend"),
                     "routes":analysis["backendRouteCount"],"requests":analysis["frontendCallCount"],
                     "findings":len(analysis["findings"])},
        "finding": {key: finding[key] for key in ("id", "ruleId", "category", "severity", "confidence",
                                                      "expected", "observed")} if finding else None,
        "evidence": evidence, "retrievedArtifacts": list(selected.values()),
        "relationships": [{key: link[key] for key in ("sourceId", "targetId", "type", "confidence")}
                          for link in relationships
                          if link["sourceId"] in selected and link["targetId"] in selected],
        "semantic": semantic, "limitations": LIMITATIONS,
    }
