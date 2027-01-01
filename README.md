# TraceGap – Full-Stack Code Analyzer

[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

TraceGap is a static code analysis tool that identifies integration gaps between frontend and backend implementations in full-stack applications.

🌐 [Try the Live Demo](https://tracegap-analyzer.onrender.com/)

## Why TraceGap?

Modern applications can look complete while containing missing API endpoints, incorrect HTTP methods or placeholder implementations.

TraceGap helps developers identify these inconsistencies before deployment by examining source code without executing the uploaded application.

## Key Features

- ZIP-based project analysis
- Frontend API request extraction
- Backend Express route detection
- HTTP method mismatch detection
- Potential placeholder implementation detection
- Evidence-backed findings
- Automatic exclusion of dependencies and generated files

## Detection Rules

| Rule ID | Detection | Status |
|---------|-----------|--------|
| API-001 | Missing backend route | Implemented |
| API-002 | HTTP method mismatch | Implemented |
| MOCK-001 | Potential hollow implementation | Implemented |

## Example

A frontend application makes the following request.

```javascript
axios.post('/api/users', userData);
```

However, the backend only defines this route.

```javascript
app.get('/api/users', getUsers);
```

TraceGap can identify this inconsistency and report an
API-002 HTTP method mismatch.

## How It Works

1. Upload a source-code project as a ZIP file.
2. Extract and inventory the project files.
3. Identify supported frontend API requests.
4. Extract backend routes and associated handlers.
5. Compare requests against available routes.
6. Generate findings with supporting evidence.

## Technology Stack

| Component | Technology |
|-----------|------------|
| Backend | Python, FastAPI |
| Analysis Engine | Rule-based static analysis |
| Supported Source Files | JavaScript, TypeScript, JSX, TSX |
| Frontend Request Detection | Axios, Fetch |
| Backend Route Detection | Express.js |
| Deployment | Render |

## Local Installation

### Clone the repository

```bash
git clone https://github.com/RThanushree05/tracegap-analyzer.git
cd tracegap-analyzer
```

### Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

For Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Install dependencies

```bash
pip install -r requirements.txt
```

### Start the application

```bash
uvicorn main:app --reload
```

Open http://127.0.0.1:8000 in your browser.

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/health | Engine status and capabilities |
| POST | /api/upload | Upload and analyze a ZIP project |

## Current Limitations

- Analysis relies on predefined rules and source-code patterns.
- Dynamically generated routes may require manual verification.
- Findings should be reviewed by developers.
- Static analysis cannot guarantee runtime correctness.

## Roadmap

- [x] Frontend and backend API matching
- [x] HTTP method verification
- [x] Placeholder implementation detection
- [ ] End-to-end feature chain verification
- [ ] Database operation verification
- [ ] Authorization guard detection
- [ ] Additional framework support

## Contributing

Contributions, bug reports and suggestions are welcome.
Please open an issue describing the proposed improvement before submitting major changes.
