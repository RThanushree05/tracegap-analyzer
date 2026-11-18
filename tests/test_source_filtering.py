"""Application-owned source filtering, checked end to end through /api/upload."""
import io
import zipfile

from fastapi.testclient import TestClient

import main

client = TestClient(main.app)

FRONT = 'import axios from "axios";\nexport const a = () => axios.get("/api/profile");\n'
BACK = 'const app = require("express")();\napp.get("/api/profile", (q, r) => r.json({}));\n'
# Would create calls, routes and a finding if it were analyzed.
POISON = 'axios.post("/api/poison", {});\napp.get("/api/poison-route", () => {});\n'


def upload(files: dict, name="proj.zip"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for path, text in files.items():
            z.writestr(path, text)
    r = client.post("/api/upload", files={"file": (name, buf.getvalue(), "application/zip")})
    assert r.status_code == 200, r.text
    return r.json()


def test_ignored_files_do_not_contribute_anywhere():
    clean = upload({"app/src/api.js": FRONT, "app/server/index.js": BACK})
    noisy = upload(
        {
            "app/src/api.js": FRONT,
            "app/server/index.js": BACK,
            "app/node_modules/lib/index.js": POISON,
            "app/dist/bundle.js": POISON,
            "app/build/out.ts": POISON,
            "app/.next/server/page.js": POISON,
            "app/vendor/x.py": "print('x')\n",
            "app/public/app.min.js": POISON,
            "app/types/index.d.ts": POISON,
        }
    )

    for key in ("filesScanned", "sourceFiles", "totalLines", "extensions", "languages"):
        assert noisy[key] == clean[key], key

    a, c = noisy["analysis"], clean["analysis"]
    assert a["frontendCallCount"] == c["frontendCallCount"] == 1
    assert a["backendRouteCount"] == c["backendRouteCount"] == 1
    assert a["findings"] == [] and a["matched"] == 1
    assert not any("poison" in x["path"] for x in a["frontendCalls"] + a["backendRoutes"])
    assert not any(f["path"].split("/")[1] in {"node_modules", "dist", "build", ".next", "vendor"} for f in noisy["files"])
    assert noisy["ignored"]["node_modules"] == 1 and noisy["ignored"]["generated files"] == 2


def test_evidence_paths_are_preserved_for_analyzed_files():
    r = upload({"app/src/api.js": 'axios.post("/api/x", {});\n', "app/node_modules/a/i.js": POISON})
    call = r["analysis"]["frontendCalls"][0]
    assert call["file"] == "app/src/api.js" and call["line"] == 1
    assert r["analysis"]["findings"][0]["frontend"]["file"] == "app/src/api.js"
    assert "app/src/api.js" in {f["path"] for f in r["files"]}


def test_project_root_named_like_a_build_folder_is_still_analyzed():
    r = upload({"build/src/api.js": FRONT, "build/server.js": BACK})
    assert r["analysis"]["frontendCallCount"] == 1 and r["analysis"]["matched"] == 1
    assert "build" not in r["ignored"]


def test_nested_build_folder_is_ignored_even_with_a_normal_root():
    r = upload({"app/src/api.js": FRONT, "app/src/build/gen.js": POISON})
    assert r["analysis"]["frontendCallCount"] == 1
    assert r["ignored"]["build"] == 1
