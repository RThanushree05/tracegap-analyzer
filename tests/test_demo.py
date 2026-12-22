from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from fastapi.testclient import TestClient

from analyzer import analyze_project
from evaluate import evaluate
from main import app
from retrieval import retrieve
from scan_store import get_scan

SHOWCASE = Path(__file__).resolve().parents[1] / "fixtures" / "showcase"


def upload(client):
    archive = BytesIO()
    with ZipFile(archive, "w") as zip_file:
        for path in SHOWCASE.rglob("*"):
            if path.is_file():
                zip_file.write(path, path.relative_to(SHOWCASE))
    result = client.post("/api/upload", files={"file": ("showcase.zip", archive.getvalue())})
    assert result.status_code == 200
    return result.json()


def test_showcase_ground_truth_and_connected_chain():
    assert evaluate(SHOWCASE) == {"tp": 3, "fp": 0, "fn": 0, "precision": 1, "recall": 1, "f1": 1}
    twin = analyze_project(SHOWCASE)["digitalTwin"]
    assert twin["stats"]["completeChains"] == 1
    assert twin["stats"]["unresolved"] == 2
    ids = {node["id"] for node in twin["artifacts"]}
    assert all(link["sourceId"] in ids and (link["targetId"] is None or link["targetId"] in ids)
               for link in twin["relationships"])
    assert twin == analyze_project(SHOWCASE)["digitalTwin"]


def test_missing_key_scan_and_retrieval(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    client = TestClient(app)
    data = upload(client)
    scan_id = data["scanId"]
    assert data["services"] == {"ai": False, "exact": True, "graph": True, "semantic": False}
    assert client.post(f"/api/scans/{scan_id}/ask", json={"question": "Enrollment"}).status_code == 503
    scan = get_scan(scan_id)
    context = retrieve(scan, "create enrollment", finding=data["analysis"]["findings"][0])
    assert {"exact", "graph"} <= {item["retrieval"] for item in context["evidence"]}
    assert any(item["type"] == "MODEL" for item in context["retrievedArtifacts"])


def test_scan_ai_contract_and_reverification(monkeypatch):
    import scan_api

    class ProviderStub:
        embedding = ""

        def generate(self, task, context, schema):
            if schema.__name__ == "Choice":
                return {"routeId": context["options"][0]["id"]}
            assert context["evidence"]
            citation = context["evidence"][0]["citation"]
            if schema.__name__ == "Answer":
                return {"answer": "Fixture response", "uncertainty": "Static only", "evidenceUsed": [citation]}
            return dict.fromkeys(schema.model_fields, "Fixture response") | {"evidenceUsed": [citation]}

    monkeypatch.setattr(scan_api, "configured_provider", ProviderStub)
    client = TestClient(app)
    data = upload(client)
    base = f'/api/scans/{data["scanId"]}'
    explain = client.post(base + "/findings/F-001/explain")
    assert explain.status_code == 200
    assert explain.json()["confidence"] == "VERIFIED"
    assert client.post(base + "/ask", json={"question": "Which model handles enrollment?"}).status_code == 200
    for finding in ("F-001", "F-002"):
        prefix = base + f"/findings/{finding}"
        candidate = client.post(prefix + "/candidate")
        assert candidate.status_code == 200
        assert "frontend/Enrollment.jsx" in candidate.json()["diff"]
        payload = {"candidateId": candidate.json()["candidateId"]}
        assert client.post(prefix + "/verify", json=payload).json() == {"status": "STRUCTURALLY_RESOLVED"}
    assert get_scan(data["scanId"]).sources["frontend/Enrollment.jsx"] == (
        SHOWCASE / "frontend/Enrollment.jsx").read_bytes()


def test_missing_service_targets_and_comment_calls(tmp_path):
    (tmp_path / "services").mkdir()
    (tmp_path / "services" / "sample.js").write_text("function real() { return 1; }")
    (tmp_path / "controller.js").write_text("""
const service = require("./services/sample");
function handler() {
  // service.real()
  const message = "service.real()";
  return service.missing();
}
app.get("/api/example", handler);
app.get("/api/unknown", importedHandler);
""")
    twin = analyze_project(tmp_path)["digitalTwin"]
    calls = [link for link in twin["relationships"] if link["type"] == "CALLS_SERVICE"]
    assert len(calls) == 1
    assert calls[0]["targetId"] is None
    assert calls[0]["confidence"] == "UNRESOLVED"
    assert any(link["type"] == "HANDLED_BY" and not link["targetId"] for link in twin["relationships"])


def test_named_service_import_and_call_evidence(tmp_path):
    (tmp_path / "services").mkdir()
    (tmp_path / "services" / "enrollment.js").write_text("export function list() { return []; }")
    (tmp_path / "controller.js").write_text(
        'import { list as listEntries } from "./services/enrollment";\n'
        'function handler() {\n  return listEntries();\n}\n'
        'app.get("/api/enrollments", handler);\n'
    )
    twin = analyze_project(tmp_path)["digitalTwin"]
    link = next(link for link in twin["relationships"] if link["type"] == "CALLS_SERVICE")
    assert link["confidence"] == "VERIFIED"
    assert link["evidence"] == {"file": "controller.js", "line": 3, "snippet": "return listEntries();"}


def test_gemini_adapter_rejects_unknown_citation(monkeypatch):
    import json
    import pytest
    from ai_service import AIError, Answer, Gemini

    engine = Gemini()

    def request(resource, payload):
        assert resource[1] == "generateContent"
        assert payload["generationConfig"]["responseMimeType"] == "application/json"
        response = {"answer": "An answer", "uncertainty": "Static only", "evidenceUsed": ["E2"]}
        return {"candidates": [{"content": {"parts": [{"text": json.dumps(response)}]}}]}

    monkeypatch.setattr(engine, "request", request)
    with pytest.raises(AIError, match="citation"):
        engine.generate("Identify handler", {"evidence": [{"citation": "E1"}]}, Answer)
    result = engine.generate("Identify handler", {"evidence": [{"citation": "E2"}]}, Answer)
    assert result["evidenceUsed"] == ["E2"]


def test_semantic_retrieval_ranks_scan_artifacts():
    class EmbeddingStub:
        embedding = "test"

        def embed(self, texts):
            return [[1, 0] if "'MODEL'" in text or text == "student records" else [0, 1]
                    for text in texts]

    client = TestClient(app)
    result = upload(client)
    context = retrieve(get_scan(result["scanId"]), "student records", EmbeddingStub())
    assert context["semantic"] == "used"
    assert any(item.get("type") == "MODEL" and item["retrieval"] == "semantic"
               for item in context["evidence"])
