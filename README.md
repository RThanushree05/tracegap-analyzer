# TraceGap M4 · Local demo

On macOS run `bash run-mac.sh` from the extracted folder. Open http://127.0.0.1:8008. The launcher reads your M4 .env or falls back to ~/Downloads/tracegap-m3/.env without copying it. The demo login accepts a username and a throwaway password of at least four characters. Use sample code only.

## Quick tests

- fixtures/showcase.zip demonstrates the full Express flow, three findings and the structural fix check.
- fixtures/django-demo.zip maps a named HTML form through a literal include to a view marked require_POST. The second URL has an unknown method.
- fixtures/fastapi-demo.zip has one match and one method mismatch.
- fixtures/flask-demo.zip has a GET form and matching handler.
- fixtures/dynamic-demo.zip demonstrates local path matching and unresolved server addresses.

Python support is partial. M4 reads function and class names, direct app decorators and selected Django paths. Dynamic registration, complex routers, blueprints and indirect imports can be missed. Unknown Python paths stay unassessed. The five-step service and model trace and suggested edits are designed for supported JavaScript patterns. Python declarations do not measure ML accuracy. Library filtering uses filenames and line lengths and may miss or exclude files. Always inspect skipped items.

The assistant can send source evidence and README titles to Gemini. The defaults allow 20 AI actions per scan and 30 outbound attempts per minute per process, including retries and embeddings. The meter shows provider-reported tokens. It cannot determine account balance. These limits reset with process state and do not provide per-user billing controls.

## Deployment

Run bash deploy-railway.sh --check for local packaging checks only. Running bash deploy-railway.sh without that flag targets the existing TraceGap production service and requires a signed-in Railway CLI. It uploads runtime files only. Configure Gemini separately on Railway. The demo lacks production authentication and persistent history. Restrict access and avoid confidential uploads.

# TraceGap · Application Implementation Integrity Analyzer

TraceGap scans ZIP archives of JavaScript and TypeScript applications for implementation gaps, produces source-backed findings, and maps supported frontend, Express, function, service, and model relationships. FastAPI serves the dashboard and API. Scans work with AI disabled.

## Run locally

Requires Python 3.10+.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8008
```

On Windows PowerShell, activate with `.\.venv\Scripts\Activate.ps1`. Open http://127.0.0.1:8008.

## Gemini

Set `AI_PROVIDER=gemini` and set `GEMINI_API_KEY` privately in the server environment. `GEMINI_MODEL` defaults to `gemini-3.8-flash`. If that model is unavailable to your account, set the identifier of a model supporting structured JSON output. To enable semantic retrieval, set `GEMINI_EMBEDDING_MODEL` to an embedding model enabled for your account. Exact and graph retrieval work without an embedding model.

If using a local `.env`, copy `.env.example` to `.env`, populate it privately, and start with:

```bash
python -m uvicorn main:app --host 127.0.0.1 --port 8008 --env-file .env
```

Configure the key only for projects whose selected source evidence can be sent to Gemini. The app sends bounded, retrieved context for AI requests. Optional embeddings send a bounded sample of artifact descriptions and snippets. Upload and static analysis run locally.

## Showcase

Create a ZIP rooted at the contents of `fixtures/showcase`:

```bash
python -c "import shutil; shutil.make_archive('tracegap-showcase', 'zip', 'fixtures/showcase')"
```

1. In New Scan, upload `tracegap-showcase.zip` and run the scan.
2. In Overview, check that there is one complete request chain and three findings.
3. In Digital Twin, select **GET /api/enrollments** and follow the route to `readEnrollments`, service method `list`, then `Enrollment.js`. The fixture stores sample records in memory.
4. In Findings, open **API-001**, inspect retrieved context, then select **Explain with AI**.
5. Select **Generate candidate fix**. The evidence supports changing `/api/enrollment/new` to `/api/enrollments/new`. Select **Re-verify** to compare the edited request against the routes on a temporary copy. A successful static check reads **STRUCTURALLY RESOLVED**.
6. Open the floating Ask TraceGap panel and ask **Which model handles the GET /api/enrollments request?** Open the retrieved context to inspect file and line citations.
7. In Overview, open **View health report**, then **Print / Save as PDF**. Optional JSON data is under Developer export. It can contain source snippets and is for external tools only.

With Gemini unavailable, the upload, graph, findings, retrieved context, and report remain available. The AI buttons report the configuration or provider error.

Ground truth is in `fixtures/showcase/ground-truth.json`. It includes the enrollment path mismatch, POST versus PUT at `/api/enrollments/revise`, and a likely hollow `POST /confirm` handler under the mounted router. The healthy list request provides the complete chain.

## Checks

```bash
python -m py_compile analyzer.py main.py
PYTHONPATH=. python -m pytest -q
python evaluate.py fixtures/showcase
```

The evaluation counts rule/file/line matches against fixture expectations. Its precision, recall and F1 describe that fixture only.

## Coverage and limitations

- Supported static patterns include axios/fetch, Express route declarations, simple local router mounts, and named functions. Service and model edges rely on simple local imports and recognizable method calls. Dynamic wiring, complex export indirection, framework-specific ORM behavior and runtime semantics remain outside coverage.
- Candidate edits are limited to unambiguous single-line direct axios calls with static paths and compatible signatures. The Gemini response selects a bounded candidate. Re-verification reads a temporary copy of the analyzed JS/TS files and checks route alignment. It never executes uploaded code or changes the original archive.
- The latest eight scans are held in one process. A restart or eviction clears their AI and verification state. Use one worker for the demo. Default limits are 200 MiB compressed and 50,000 archive entries. Filtering retains up to 15,000 relevant files and 80 MiB total, skipping files above 2 MiB each.
- Planned work includes parser-based coverage, deeper import and ORM resolution, persisted scan history, and broader evaluation.

## Exhibition UI

The default route opens an immersive TraceGap landing page. Choose **Launch analyzer** to open the presentation-mode access screen, then enter any email/username and a password of at least four characters. This is a **demo session gate only**; it does not store credentials or provide production authentication.

The application workspace uses a top dock navigation. After running a scan, **Overview** presents a supported relationship match score, findings, Digital Twin statistics, AI/RAG status, and quick navigation into Findings, the Digital Twin and Ask TraceGap.

For Gemini resilience, generation requests use `GEMINI_MODEL` first and retry transient 429/5xx responses before trying values in `GEMINI_FALLBACK_MODELS`. The supplied `.env.example` uses `gemini-3.8-flash` with `gemini-3.5-flash-lite` as fallback and `gemini-embedding-001` for optional semantic retrieval.

## M4 dashboard check

Run locally on port 8008. Choose New Scan and upload fixtures/showcase.zip.
Expect one match in three requests, two mismatches and a separate possible fixed response.
The percentage counts matching paths and methods among compared requests only.
The assessment comes from rules and works without Gemini. The first item follows analyzer order with route issues ahead of possible placeholder responses. It does not rank business impact.
Try fixtures/mounted-router.zip for a matching example and fixtures/external-request.zip for an unavailable comparison.
Use demo data only. Demo access does not authenticate users.
