"""Unit tests for the analyzer behaviors the UI depends on."""

from pathlib import Path

from analyzer import RULE_IDS, analyze_project, walk_project

CALL = 'axios.post("/api/ghost", {});\n'
ROUTE = 'app.get("/api/ghost", (req, res) => res.json({}));\n'


def make_project(tmp_path: Path) -> Path:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "Form.tsx").write_text(
        'import axios from "axios";\n' + 'axios.post("/api/register", {});\n'
    )
    (tmp_path / "server.js").write_text(
        'app.post("/api/register", (req, res) => res.json({}));\n'
        'app.get("/api/users", (req, res) => res.json([]));\n'
    )
    return tmp_path


def test_dependency_folders_are_not_analyzed(tmp_path):
    project = make_project(tmp_path)
    (project / "node_modules" / "lib").mkdir(parents=True)
    (project / "node_modules" / "lib" / "index.js").write_text(CALL + ROUTE)
    (project / "dist").mkdir()
    (project / "dist" / "bundle.js").write_text(CALL)

    result = analyze_project(project)

    assert result["frontendCallCount"] == 1
    assert result["backendRouteCount"] == 2
    assert all("node_modules" not in c["file"] for c in result["frontendCalls"])


def test_walk_reports_skipped_folder_counts(tmp_path):
    project = make_project(tmp_path)
    (project / "node_modules" / "a").mkdir(parents=True)
    for name in ("one.js", "two.js", "three.json"):
        (project / "node_modules" / "a" / name).write_text("x")

    files, ignored = walk_project(project)

    assert ignored == {"node_modules": 3}
    assert all("node_modules" not in p.parts for p in files)


def test_macosx_noise_is_skipped_silently(tmp_path):
    project = make_project(tmp_path)
    (project / "__MACOSX").mkdir()
    (project / "__MACOSX" / "._Form.tsx").write_text("x")

    _, ignored = walk_project(project)

    assert ignored == {}


def test_matched_calls_are_returned_with_their_route(tmp_path):
    result = analyze_project(make_project(tmp_path))

    assert result["matched"] == 1
    assert len(result["matches"]) == 1
    pair = result["matches"][0]
    assert pair["frontend"]["path"] == "/api/register"
    assert pair["backend"]["file"] == "server.js"


def test_evidence_snippet_is_the_source_line(tmp_path):
    result = analyze_project(make_project(tmp_path))

    call = result["frontendCalls"][0]
    route = result["backendRoutes"][0]
    assert call["snippet"] == 'axios.post("/api/register", {});'
    assert route["snippet"].startswith('app.post("/api/register"')


def test_findings_carry_a_stable_rule_id(tmp_path):
    project = make_project(tmp_path)

    (project / "src" / "Other.tsx").write_text(
        'axios.post("/api/users", {});\n'
    )

    (project / "src" / "Lost.tsx").write_text(
        'axios.get("/nowhere", {});\n'
    )

    result = analyze_project(project)

    by_category = {
        f["category"]: f["ruleId"]
        for f in result["findings"]
    }

    assert (
        by_category["HTTP_METHOD_MISMATCH"]
        == RULE_IDS["HTTP_METHOD_MISMATCH"]
    )

    assert (
        by_category["API_ROUTE_MISMATCH"]
        == RULE_IDS["API_ROUTE_MISMATCH"]
    )


def test_mounted_router_resolves_effective_path(tmp_path):
    project = tmp_path / "project"

    frontend = project / "frontend"
    routes = project / "backend" / "routes"

    frontend.mkdir(parents=True)
    routes.mkdir(parents=True)

    (frontend / "Register.jsx").write_text(
        '''
import axios from "axios";

export async function registerUser(data) {
    return axios.post("/api/auth/register", data);
}
'''
    )

    (project / "backend" / "server.js").write_text(
        '''
const express = require("express");
const authRouter = require("./routes/authRoutes");

const app = express();

app.use("/api/auth", authRouter);
'''
    )

    (routes / "authRoutes.js").write_text(
        '''
const express = require("express");
const router = express.Router();

router.post("/register", (req, res) => {
    res.json({ success: true });
});

module.exports = router;
'''
    )

    result = analyze_project(project)

    assert result["frontendCallCount"] == 1
    assert result["matched"] == 1
    assert result["mismatched"] == 0

    assert any(
        route["normalizedPath"] == "/api/auth/register"
        and route["method"] == "POST"
        for route in result["backendRoutes"]
    )

def test_axios_instance_with_base_url_is_resolved_earlier_case(tmp_path):
    project = tmp_path / "axios-instance"

    frontend = project / "frontend"
    backend = project / "backend"

    frontend.mkdir(parents=True)
    backend.mkdir(parents=True)

    (frontend / "api.js").write_text(
        '''
import axios from "axios";

const api = axios.create({
    baseURL: "/api"
});

export async function register(data) {
    return api.post("/register", data);
}
'''
    )

    (backend / "server.js").write_text(
        '''
const express = require("express");
const app = express();

app.post("/api/register", (req, res) => {
    res.json({ success: true });
});
'''
    )

    result = analyze_project(project)

    assert result["frontendCallCount"] == 1
    assert result["matched"] == 1
    assert result["mismatched"] == 0

    call = result["frontendCalls"][0]

    assert call["path"] == "/api/register"
    assert call["normalizedPath"] == "/api/register"


def test_axios_instance_with_base_url_is_resolved(tmp_path):
    project = tmp_path / "axios-instance"

    frontend = project / "frontend"
    backend = project / "backend"

    frontend.mkdir(parents=True)
    backend.mkdir(parents=True)

    (frontend / "api.js").write_text(
        '''
import axios from "axios";

const api = axios.create({
    baseURL: "/api"
});

export async function register(data) {
    return api.post("/register", data);
}
'''
    )

    (backend / "server.js").write_text(
        '''
const express = require("express");
const app = express();

app.post("/api/register", (req, res) => {
    res.json({ success: true });
});
'''
    )

    result = analyze_project(project)

    assert result["frontendCallCount"] == 1
    assert result["matched"] == 1
    assert result["mismatched"] == 0

    call = result["frontendCalls"][0]

    assert call["path"] == "/api/register"
    assert call["normalizedPath"] == "/api/register"


def test_findings_have_canonical_evidence_schema_earlier_case(tmp_path):
    project = make_project(tmp_path)

    (project / "src" / "Missing.tsx").write_text(
        'axios.get("/api/missing", {});\n'
    )

    result = analyze_project(project)

    finding = next(
        item
        for item in result["findings"]
        if item["category"] == "API_ROUTE_MISMATCH"
        and item["frontend"]["path"] == "/api/missing"
    )

    assert finding["id"].startswith("F-")
    assert finding["confidence"] == "VERIFIED"

    assert finding["expected"]["method"] == "GET"
    assert finding["expected"]["path"] == "/api/missing"

    assert finding["observed"]["kind"] == "NO_COMPATIBLE_ROUTE"

    assert isinstance(finding["evidence"], list)
    assert len(finding["evidence"]) >= 1

    evidence = finding["evidence"][0]

    assert evidence["role"] == "FRONTEND_REQUEST"
    assert evidence["file"].endswith("Missing.tsx")
    assert evidence["line"] >= 1
    assert "axios.get" in evidence["snippet"]


def test_hardcoded_success_handler_is_flagged_as_possible_hollow(tmp_path):
    project = tmp_path / "hollow-handler"
    project.mkdir()

    (project / "server.js").write_text(
        '''
const express = require("express");
const app = express();

app.post("/api/register", (req, res) => {
    res.json({ success: true });
});
'''
    )

    result = analyze_project(project)

    hollow_findings = [
        finding
        for finding in result["findings"]
        if finding["category"] == "POSSIBLE_HOLLOW_IMPLEMENTATION"
    ]

    assert len(hollow_findings) == 1

    finding = hollow_findings[0]

    assert finding["ruleId"] == "MOCK-001"
    assert finding["confidence"] == "LIKELY"
    assert finding["severity"] == "MEDIUM"
    assert finding["evidence"][0]["file"] == "server.js"


def test_handler_with_meaningful_operation_is_not_flagged_as_hollow(tmp_path):
    project = tmp_path / "real-handler"
    project.mkdir()

    (project / "server.js").write_text(
        '''
const express = require("express");
const app = express();

app.post("/api/register", async (req, res) => {
    await userService.register(req.body);
    res.json({ success: true });
});
'''
    )

    result = analyze_project(project)

    hollow_findings = [
        finding
        for finding in result["findings"]
        if finding["category"] == "POSSIBLE_HOLLOW_IMPLEMENTATION"
    ]

    assert hollow_findings == []


def test_findings_have_canonical_evidence_schema(tmp_path):
    project = make_project(tmp_path)

    (project / "src" / "Missing.tsx").write_text(
        'axios.get("/api/missing", {});\n'
    )

    result = analyze_project(project)

    finding = next(
        item
        for item in result["findings"]
        if item["category"] == "API_ROUTE_MISMATCH"
        and item["frontend"]["path"] == "/api/missing"
    )

    assert finding["id"].startswith("F-")
    assert finding["confidence"] == "VERIFIED"

    assert finding["expected"]["method"] == "GET"
    assert finding["expected"]["path"] == "/api/missing"

    assert finding["observed"]["kind"] == "NO_COMPATIBLE_ROUTE"

    assert isinstance(finding["evidence"], list)
    assert len(finding["evidence"]) >= 1

    evidence = finding["evidence"][0]

    assert evidence["role"] == "FRONTEND_REQUEST"
    assert evidence["file"].endswith("Missing.tsx")
    assert evidence["line"] >= 1
    assert "axios.get" in evidence["snippet"]


def test_named_route_handler_is_resolved_across_files(tmp_path):
    project = tmp_path / "handler-mapping"

    frontend = project / "frontend"
    backend = project / "backend"
    routes = backend / "routes"
    controllers = backend / "controllers"

    frontend.mkdir(parents=True)
    routes.mkdir(parents=True)
    controllers.mkdir(parents=True)

    (frontend / "Register.jsx").write_text(
        '''
import axios from "axios";

export async function register(data) {
    return axios.post("/api/register", data);
}
'''
    )

    (backend / "server.js").write_text(
        '''
const express = require("express");
const authRouter = require("./routes/authRoutes");

const app = express();

app.use("/api", authRouter);
'''
    )

    (routes / "authRoutes.js").write_text(
        '''
const express = require("express");
const router = express.Router();

const {
    registerUser
} = require("../controllers/authController");

router.post("/register", registerUser);

module.exports = router;
'''
    )

    (controllers / "authController.js").write_text(
        '''
async function registerUser(req, res) {
    await userService.register(req.body);

    res.json({
        success: true
    });
}

module.exports = {
    registerUser
};
'''
    )

    result = analyze_project(project)

    assert result["matched"] == 1

    handlers = result["handlerArtifacts"]

    register_handler = next(
        handler
        for handler in handlers
        if handler["name"] == "registerUser"
    )

    assert register_handler["file"].endswith(
        "backend/controllers/authController.js"
    )

    assert register_handler["line"] >= 1

    relationships = result["relationships"]

    handled_by = next(
        relationship
        for relationship in relationships
        if relationship["type"] == "HANDLED_BY"
    )

    assert handled_by["handler"] == "registerUser"
    assert handled_by["method"] == "POST"
    assert handled_by["path"] == "/api/register"


def test_handler_calls_imported_service(tmp_path):
    project = tmp_path / "service-chain"

    controllers = project / "backend" / "controllers"
    services = project / "backend" / "services"

    controllers.mkdir(parents=True)
    services.mkdir(parents=True)

    (controllers / "authController.js").write_text(
        '''
const userService = require("../services/userService");

async function registerUser(req, res) {
    await userService.register(req.body);
    res.json({ success: true });
}
'''
    )

    (services / "userService.js").write_text(
        '''
async function register(data) {
    return data;
}
'''
    )

    result = analyze_project(project)

    relation = next(
        r
        for r in result["relationships"]
        if r["type"] == "CALLS_SERVICE"
    )

    assert relation["from"] == "registerUser"
    assert relation["service"] == "userService"
    assert relation["method"] == "register"
    assert relation["serviceFile"].endswith(
        "backend/services/userService.js"
    )


def test_service_persists_to_imported_model(tmp_path):
    project = tmp_path / "persistence-chain"

    services = project / "backend" / "services"
    models = project / "backend" / "models"

    services.mkdir(parents=True)
    models.mkdir(parents=True)

    (services / "userService.js").write_text(
        '''
const User = require("../models/User");

async function register(data) {
    return User.create(data);
}
'''
    )

    (models / "User.js").write_text(
        '''
module.exports = {};
'''
    )

    result = analyze_project(project)

    relation = next(
        r
        for r in result["relationships"]
        if r["type"] == "PERSISTS_TO"
    )

    assert relation["from"] == "register"
    assert relation["model"] == "User"
    assert relation["operation"] == "create"
    assert relation["modelFile"].endswith(
        "backend/models/User.js"
    )


def test_unused_service_import_does_not_create_relationship(tmp_path):
    project = tmp_path / "unused-service"

    controllers = project / "backend" / "controllers"
    services = project / "backend" / "services"

    controllers.mkdir(parents=True)
    services.mkdir(parents=True)

    (controllers / "authController.js").write_text(
        '''
const auditService = require("../services/auditService");

async function registerUser(req, res) {
    res.json({ success: true });
}
'''
    )

    (services / "auditService.js").write_text(
        '''
async function writeLog(data) {
    return data;
}
'''
    )

    result = analyze_project(project)

    assert not any(
        r["type"] == "CALLS_SERVICE"
        and r.get("service") == "auditService"
        for r in result["relationships"]
    )


def test_full_route_handler_service_model_chain(tmp_path):
    project = tmp_path / "full-chain"

    frontend = project / "frontend"
    backend = project / "backend"
    routes = backend / "routes"
    controllers = backend / "controllers"
    services = backend / "services"
    models = backend / "models"

    frontend.mkdir(parents=True)
    routes.mkdir(parents=True)
    controllers.mkdir(parents=True)
    services.mkdir(parents=True)
    models.mkdir(parents=True)

    (frontend / "Register.jsx").write_text(
        '''
import axios from "axios";

export async function register(data) {
    return axios.post("/api/register", data);
}
'''
    )

    (backend / "server.js").write_text(
        '''
const express = require("express");
const authRouter = require("./routes/authRoutes");

const app = express();

app.use("/api", authRouter);
'''
    )

    (routes / "authRoutes.js").write_text(
        '''
const express = require("express");
const router = express.Router();

const {
    registerUser
} = require("../controllers/authController");

router.post("/register", registerUser);

module.exports = router;
'''
    )

    (controllers / "authController.js").write_text(
        '''
const userService = require("../services/userService");

async function registerUser(req, res) {
    const user = await userService.register(req.body);
    res.json({ success: true, user });
}

module.exports = {
    registerUser
};
'''
    )

    (services / "userService.js").write_text(
        '''
const User = require("../models/User");

async function register(data) {
    return User.create(data);
}

module.exports = {
    register
};
'''
    )

    (models / "User.js").write_text(
        '''
module.exports = {};
'''
    )

    result = analyze_project(project)

    assert result["matched"] == 1

    relationship_types = {
        relation["type"]
        for relation in result["relationships"]
    }

    assert "HANDLED_BY" in relationship_types
    assert "CALLS_SERVICE" in relationship_types
    assert "PERSISTS_TO" in relationship_types
