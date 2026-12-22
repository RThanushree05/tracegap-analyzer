"""Explain static results without scoring unobserved application behavior."""


def assess(analysis, stack):
    calls = analysis["frontendCallCount"]
    routes = analysis["backendRouteCount"]
    backend = stack["backend"]
    reason = None
    if analysis["pythonFrameworks"]:
        if not backend:
            stack["backend"]=backend=analysis["pythonFrameworks"][0]
        stack.update(coverage="partial", adapter="mixed" if backend=="Express" else "python",
                     supportedChecks=["Python function and class declarations","Literal routes and selected view links","HTTP comparison where methods are explicit"],
                     unsupportedChecks=["runtime behavior","complete router expansion","Python repair"],
                     message="Selected Python declarations and direct routes. Dynamic routers and runtime behavior are outside coverage.")
    if not calls and (routes or analysis["pythonSymbols"]):
        reason = f"Found {routes} server routes and no supported page requests. Server-rendered pages may work without axios or fetch. See Evidence for source details."
    elif routes and all(r["method"]=="UNKNOWN" for r in analysis["backendRoutes"]):
        reason = "The URL declarations do not specify accepted methods. Inspect the Django views before comparing requests."
    elif backend and backend != "Express" and not analysis["pythonFrameworks"]:
        reason = f"TraceGap detected {backend}. Route comparisons for this framework are unavailable. Check this backend manually."
    elif not routes and not calls:
        reason = "Include both the frontend and server source. TraceGap looks for axios, fetch or HTML forms and supported Express, Django, Flask or FastAPI routes."
    elif not routes:
        reason = "No supported routes were detected. Include the server folder in the ZIP or check whether the API lives in another project."
    elif not calls:
        reason = "No supported frontend requests were detected. Include the source that calls your server using axios or fetch."

    elif not (analysis["matched"] + analysis["mismatched"]):
        reason = "No local requests could be compared. Check external services and dynamically built addresses separately."

    findings = analysis["findings"]
    for f in findings:
        rule = f["ruleId"]
        call = f.get("frontend") or f["evidence"][0]
        if rule == "API-002":
            method = f["backend"]["method"]
            impact = f'The page sends {call["method"]}, but the server lists {method} for this path. The server may reject the action.'
            action = f'Check which method the action needs. Align both sides, then retry the action and verify the result.'
        elif rule == "API-001":
            related = (f.get("possibleRelatedRoute") or {}).get("route")
            impact = "The request may never reach the server code that handles this action."
            action = (f'Check whether {related.get("normalizedPath") or related["path"]} handles this action before changing the request.'
                      if related else "Check the server route and any shared URL prefix. Confirm the API is in this project before adding a route.")
        elif rule == "MOCK-001":
            impact = "The page may show success even if nothing changed. This could also be an intentional test response."
            action = "Try the action with test data and reload. Check whether the expected change persisted before editing the handler."
        else:
            continue
        f.update(impact=impact, nextStep=action)

    # Prioritize concrete mismatches over possible placeholders.
    findings.sort(key=lambda f: f["ruleId"] == "MOCK-001")
    gaps = analysis["mismatched"]
    total = analysis["matched"] + gaps
    if reason:
        title = "API comparison unavailable"
    elif gaps:
        title = "1 request needs attention" if gaps == 1 else f"{gaps} requests need attention"
    elif findings:
        title = "Requests match. Check the responses."
    else:
        title = "All checked requests match"
    detail = reason or f'{analysis["matched"]} of {total} requests matched a server route by address and HTTP method.'
    if findings and any(f["ruleId"] == "MOCK-001" for f in findings):
        detail += " A handler also appears to return a fixed success message."
    if analysis["pythonFrameworks"]:
        detail += " Partial coverage for " + ", ".join(analysis["pythonFrameworks"]) + "."
    if any(c.get("resolution") for c in analysis["frontendCalls"]):
        detail += " Localhost comparisons check paths and methods only. Verify the server port separately."
    return dict(title=title, detail=detail, checked=total, unassessed=max(0, calls-total),
                firstFindingId=findings[0]["id"] if findings else None)
