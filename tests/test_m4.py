from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import pytest
from fastapi.testclient import TestClient
from main import app
from scan_store import get_scan
from retrieval import retrieve
import usage

client = TestClient(app)

def upload(files):
    data=BytesIO()
    with ZipFile(data,"w") as archive:
        for path,source in files.items():
            archive.writestr(path,source)
    res=client.post("/api/upload",files={"file":("demo.zip",data.getvalue())})
    assert res.status_code==200,res.text
    return res.json()

def test_django():
    r=upload({
        "site/urls.py":'urlpatterns=[path("api/",include("records.urls"))]',
        "records/urls.py":'urlpatterns=[path("save/",views.save,name="save")]',
        "records/views.py":'@require_POST\ndef save(request): pass',
        "templates/form.html":"""<form action="{% url 'save' %}" method="post"></form>""",
        "static/face-api.js":"function meaningless(){}"})
    a=r["analysis"]
    assert a["matched"]==1
    assert a["backendRoutes"][0]["path"]=="/api/save/"
    assert a["skippedLibraries"]==["static/face-api.js"]
    assert any(edge["type"]=="HANDLED_BY" and edge["targetId"] for edge in a["digitalTwin"]["relationships"])
    ctx=retrieve(get_scan(r["scanId"]),"Explain the project architecture")
    assert "records/views.py" in {i["file"] for i in ctx["evidence"]}
    assert all("face-api" not in i["file"] for i in ctx["evidence"])

def test_django_unknown():
    r=upload({"urls.py":'urlpatterns=[path("upload/", views.upload)]',"main.js":'fetch("/upload/")'})
    assert r["assessment"]["checked"]==0
    assert r["analysis"]["backendRoutes"][0]["method"]=="UNKNOWN"
    assert not r["analysis"]["findings"]

@pytest.mark.parametrize("framework,decorator", [("FastAPI",'@app.post("/x")'),("Flask",'@app.route("/x",methods=["POST"])')])
def test_route_handler(framework,decorator):
    r=upload({"server.py":f"app={framework}()\n{decorator}\ndef receive(): pass",
              "ui.html":'<form action="/x" method="post"></form><script>fetch("/x")</script>'})
    a=r["analysis"]
    assert (a["matched"],a["mismatched"])==(1,1)
    assert a["findings"][0]["ruleId"]=="API-002"
    assert not a["findings"][0]["repairSupported"]
    assert any(x["type"]=="HANDLED_BY" and x["targetId"] for x in a["digitalTwin"]["relationships"])

def test_client_import():
    r=upload({"server.js":'app.get("/api/tasks", list);',
       "http.ts":'const api=axios.create({baseURL:"/api"}); export default api;',
       "app.tsx":'import client from "./http"; client.get("/tasks");'})
    assert r["analysis"]["matched"]==1

@pytest.mark.parametrize("expr",['axios.get(import.meta.env.VITE_API + "/tasks")',
    'const api=axios.create({baseURL: process.env.API}); api.get("/tasks")',
    'fetch(`${BASE}/tasks`)'])
def test_env(expr):
    r=upload({"server.js":'app.get("/tasks", list);',"main.js":expr})
    a=r["analysis"]
    assert a["unresolvedRequests"][0]["possiblePath"]=="/tasks"
    assert a["matched"]==a["mismatched"]==0

def test_hosts():
    r=upload({"server.js":'app.get("/tasks", list);',
        "app.js":'axios.get("http://localhost:5000/tasks"); fetch("https://third.example/tasks"); fetch("http://localhost:5000/other")'})
    a=r["analysis"]
    assert (a["matched"],a["externalRequestCount"],a["unresolvedRequestCount"])==(1,1,1)
    assert "port" in r["assessment"]["detail"]

def test_malformed_python():
    r=upload({"main.py":"bad ! syntax","views.py":"def index(): pass"})
    assert r["analysis"]["pythonParseWarnings"]==["main.py"]
    assert r["analysis"]["pythonSymbols"][0]["name"]=="index"

def test_usage(monkeypatch):
    monkeypatch.setenv("TRACEGAP_AI_ACTIONS_PER_SCAN","1")
    monkeypatch.setenv("AI_PROVIDER","gemini")
    monkeypatch.setenv("GEMINI_API_KEY","test-only")
    monkeypatch.setenv("GEMINI_EMBEDDING_MODEL","")
    r=upload({"views.py":"def index(): pass"})
    scan=get_scan(r["scanId"])
    assert usage.reserve(scan)
    usage.record(scan,{"usageMetadata":{"totalTokenCount":35}})
    usage.record(scan,{})
    prefix="/api/scans/"+r["scanId"]
    assert client.post(prefix+"/ask",json={"question":"explain"}).status_code==429
    meter=client.post(prefix+"/usage").json()
    assert meter["reportedTokens"]==35 and meter["unmetered"]==1
    monkeypatch.setenv("TRACEGAP_AI_REQUESTS_PER_MINUTE","0")
    assert not usage.outbound()
