"""Scan-scoped analysis and candidate repair routes."""
import usage
from hashlib import sha256

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ai_service import AIError, Answer, Choice, Explanation, configured_provider
from remediation import edits, patch, verify
from retrieval import retrieve
from scan_store import get_scan

router = APIRouter(prefix="/api/scans")


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


class Verification(BaseModel):
    candidateId: str


def locate(scan_id, finding_id=None):
    scan = get_scan(scan_id)
    if not scan:
        raise HTTPException(404, "Scan expired or unavailable. Upload the project again.")
    if finding_id is None:
        return scan
    for finding in scan.result["analysis"]["findings"]:
        if finding["id"] == finding_id:
            return scan, finding
    raise HTTPException(404, "Finding is unavailable for this scan.")


def provider(scan):
    engine = configured_provider()
    if not engine:
        raise HTTPException(503, "AI is unavailable. Configure the Gemini provider and restart TraceGap.")
    if not usage.reserve(scan):
        raise HTTPException(429, "AI action limit reached for this scan. Static results remain available.")
    engine.scan = scan
    return engine


def generate(engine, task, context, schema):
    try:
        return engine.generate(task, context, schema)
    except AIError as exc:
        raise HTTPException(502, str(exc)) from exc


@router.post("/{scan_id}/findings/{finding_id}/context")
def finding_context(scan_id: str, finding_id: str):
    scan, finding = locate(scan_id, finding_id)
    return retrieve(scan, "", finding=finding)


@router.post("/{scan_id}/findings/{finding_id}/explain")
def explain(scan_id: str, finding_id: str):
    scan, finding = locate(scan_id, finding_id)
    engine = provider(scan)
    context = retrieve(scan, f'{finding["category"]} {finding["expected"]}', engine, finding)
    return {**generate(engine, "Explain this finding and recommend an action.", context, Explanation),
            "confidence": finding["confidence"], "context": context}


@router.post("/{scan_id}/ask")
def ask(scan_id: str, request: Question):
    scan = locate(scan_id)
    question = request.question.strip()
    if not question:
        raise HTTPException(422, "Enter a question about this scan.")
    engine = provider(scan)
    context = retrieve(scan, question, engine)
    result = generate(engine, question, context, Answer)
    return {**result, "evidence": context["evidence"], "retrievedArtifacts": context["retrievedArtifacts"],
            "semantic": context["semantic"]}


@router.post("/{scan_id}/findings/{finding_id}/candidate")
def candidate_fix(scan_id: str, finding_id: str):
    scan, finding = locate(scan_id, finding_id)
    options = edits(scan, finding)
    if not options:
        raise HTTPException(422, "This finding has no supported candidate edit.")
    engine = provider(scan)
    context = retrieve(scan, "", engine, finding)
    context["options"] = [{"id": key, "patch": patch(value)} for key, value in options.items()]
    selected = generate(engine, "Choose a supported route ID only if the evidence justifies the edit. "
                        "Return an empty routeId if the intended route is uncertain.", context, Choice)
    choice = options.get(selected["routeId"])
    if not choice:
        raise HTTPException(422, "Gemini did not select a supported edit.")
    candidate_id = sha256(f'{finding_id}:{selected["routeId"]}'.encode()).hexdigest()
    scan.candidates[candidate_id] = (finding_id, choice)
    return {"candidateId": candidate_id, "diff": patch(choice), "label": "AI-selected candidate edit"}


@router.post("/{scan_id}/findings/{finding_id}/verify")
def verify_candidate(scan_id: str, finding_id: str, request: Verification):
    scan, _ = locate(scan_id, finding_id)
    stored = scan.candidates.get(request.candidateId)
    if not stored or stored[0] != finding_id:
        raise HTTPException(404, "Candidate is unavailable for this finding.")
    return {"status": verify(scan, stored[1])}


@router.post("/{scan_id}/usage")
def scan_usage(scan_id: str):
    return usage.summary(locate(scan_id))
