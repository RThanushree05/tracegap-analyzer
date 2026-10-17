# Application Integrity Analyzer — Step 1

This is the first working milestone of the project.

## What it does now

- Opens a browser-based upload screen.
- Accepts a `.zip` source-code project.
- Sends the ZIP to the FastAPI backend.
- Extracts the ZIP into a temporary directory.
- Rejects ZIP path-traversal entries.
- Lists the files and file extensions found in the project.
- Deletes the temporary extracted project after the request completes.

It does **not** analyze code yet. Static analysis is Step 2.

## Run

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

### Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload
```

Open:

http://127.0.0.1:8000

## Defence explanation

The browser is only the presentation layer.

`POST /api/upload` is the backend boundary. It validates that the input is a ZIP, stores it only in a temporary working directory, performs safe extraction, inventories the source files, returns structured JSON, and then the temporary directory is removed.

This step proves that the application can safely ingest a project before the static-analysis stage is connected.
