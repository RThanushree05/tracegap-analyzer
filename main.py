from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile, BadZipFile
import shutil

from assessment import assess
from fastapi import FastAPI, File, HTTPException, UploadFile
from ai_service import availability
from remediation import edits
from scan_api import router
from scan_store import Scan, save_scan
from ingestion import IngestionLimits, extract_relevant_source
from stack_detector import detect_stack
from analyzer import (
    JS_EXTENSIONS,
    CAPABILITIES,
    ENGINE_VERSION,
    analyze_project,
    walk_project,
)
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


app = FastAPI(
    title="Application Integrity Analyzer",
    version=ENGINE_VERSION
)

app.include_router(router)

# The original single-page UI stays available at /static as a fallback.
if STATIC_DIR.is_dir():

    app.mount(
        "/static",
        StaticFiles(directory=STATIC_DIR),
        name="static"
    )


# ---------------------------------------------------------
# Languages our prototype currently recognizes
# ---------------------------------------------------------

LANGUAGE_MAP = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript / React",
    ".ts": "TypeScript",
    ".tsx": "TypeScript / React",
    ".java": "Java",
    ".c": "C",
    ".cpp": "C++",
    ".cs": "C#",
    ".php": "PHP",
    ".html": "HTML",
    ".css": "CSS",
    ".json": "JSON",
    ".md": "Markdown",
    ".yml": "YAML",
    ".yaml": "YAML",
}


SOURCE_CODE_EXTENSIONS = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".java",
    ".c",
    ".cpp",
    ".cs",
    ".php",
    ".html",
    ".css",
}


# ---------------------------------------------------------
# ENGINE STATUS AND CAPABILITIES (used by the UI)
# ---------------------------------------------------------

@app.get("/api/health")
def health():
    limits = IngestionLimits.from_env()
    return {
        "status": "ok",
        "maxUploadMiB": limits.max_upload_bytes // (1024 * 1024),
        "maxEntries": limits.max_archive_entries,
        "maxFiles": limits.max_relevant_files,
        "maxSourceMiB": limits.max_relevant_bytes // (1024 * 1024),
        "maxFileMiB": limits.max_single_file_bytes // (1024 * 1024),
        "services": availability(),
        **CAPABILITIES,
    }


# ---------------------------------------------------------
# ZIP SECURITY CHECK
# ---------------------------------------------------------

def safe_member_path(root: Path, member_name: str) -> Path:

    destination = (root / member_name).resolve()

    root_resolved = root.resolve()

    if (
        destination != root_resolved
        and root_resolved not in destination.parents
    ):
        raise HTTPException(
            status_code=400,
            detail=f"Unsafe ZIP entry detected: {member_name}"
        )

    return destination


# ---------------------------------------------------------
# SAFE ZIP EXTRACTION
# ---------------------------------------------------------

def extract_zip_safely(
    zip_path: Path,
    extract_dir: Path
) -> None:

    with ZipFile(zip_path, "r") as archive:

        members = archive.infolist()
        if len(members) > 10000 or sum(member.file_size for member in members) > 64 * 1024 * 1024:
            raise HTTPException(413, "ZIP exceeds the extraction limit (64 MiB or 10,000 entries).")
        for member in members:

            destination = safe_member_path(
                extract_dir,
                member.filename
            )

            if member.is_dir():

                destination.mkdir(
                    parents=True,
                    exist_ok=True
                )

                continue

            destination.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            with archive.open(
                member,
                "r"
            ) as source:

                with destination.open(
                    "wb"
                ) as target:

                    shutil.copyfileobj(
                        source,
                        target
                    )


# ---------------------------------------------------------
# READ SOURCE FILE INFORMATION
# ---------------------------------------------------------

def inspect_file(path: Path) -> dict:

    extension = path.suffix.lower()

    language = LANGUAGE_MAP.get(
        extension,
        "Unknown"
    )

    is_source_code = (
        extension in SOURCE_CODE_EXTENSIONS
    )

    line_count = None

    if is_source_code:

        try:

            content = path.read_text(
                encoding="utf-8",
                errors="replace"
            )

            line_count = len(
                content.splitlines()
            )

        except Exception:

            line_count = None


    return {
        "extension": extension or "[no extension]",
        "language": language,
        "isSourceCode": is_source_code,
        "lines": line_count
    }


# ---------------------------------------------------------
# COLLECT ALL PROJECT FILES
# ---------------------------------------------------------

def collect_project_files(
    project_dir: Path,
    paths: list[Path]
) -> list[dict]:

    files = []

    for path in paths:

        if not path.is_file():
            continue

        relative_path = (
            path
            .relative_to(project_dir)
            .as_posix()
        )

        file_info = inspect_file(path)

        files.append(
            {
                "path": relative_path,
                "extension": file_info["extension"],
                "language": file_info["language"],
                "isSourceCode": file_info["isSourceCode"],
                "lines": file_info["lines"],
                "sizeBytes": path.stat().st_size,
            }
        )

    return files


# ---------------------------------------------------------
# PROJECT UPLOAD ENDPOINT
# ---------------------------------------------------------

@app.post("/api/upload")
async def upload_project(
    file: UploadFile = File(...)
):

    if not file.filename:

        raise HTTPException(
            status_code=400,
            detail="No file name received."
        )


    if not file.filename.lower().endswith(
        ".zip"
    ):

        raise HTTPException(
            status_code=400,
            detail="Please upload a .zip project."
        )


    with TemporaryDirectory(
        prefix="integrity_analyzer_"
    ) as temp_dir_name:

        temp_dir = Path(temp_dir_name)

        zip_path = (
            temp_dir /
            "project.zip"
        )

        extract_dir = (
            temp_dir /
            "project"
        )

        extract_dir.mkdir(
            parents=True,
            exist_ok=True
        )


        # Save uploaded ZIP temporarily. The compressed archive can be larger
        # than the relevant-source budget because dependency/build output is
        # filtered before extraction.
        limits = IngestionLimits.from_env()

        with zip_path.open(
            "wb"
        ) as destination:

            while chunk := await file.read(
                1024 * 1024
            ):

                if destination.tell() + len(chunk) > limits.max_upload_bytes:
                    max_mb = limits.max_upload_bytes // (1024 * 1024)
                    raise HTTPException(413, f"ZIP exceeds the beta upload limit ({max_mb} MiB).")
                destination.write(chunk)


        # Inspect the archive first, then extract only application-owned/relevant
        # source. node_modules/build output/media never consume the source budget.
        try:

            ingestion = extract_relevant_source(
                zip_path,
                extract_dir,
                limits
            )

        except (BadZipFile, OSError, RuntimeError, NotImplementedError):

            raise HTTPException(
                status_code=400,
                detail="The uploaded file is not a valid ZIP archive."
            )


        # Inspect project files (dependency and build folders are skipped)

        started = perf_counter()

        paths, analyzer_ignored = walk_project(
            extract_dir
        )

        # Preserve one combined skip report for the UI/tests. Most dependency
        # folders are now removed by ingestion before walk_project ever sees them.
        ignored = dict(ingestion.get("skipped", {}))
        for name, count in analyzer_ignored.items():
            ignored[name] = ignored.get(name, 0) + count

        files = collect_project_files(
            extract_dir,
            paths
        )

        compatibility = detect_stack(
            extract_dir,
            paths
        )

        analysis = analyze_project(
            extract_dir, paths, require_comparable_routes=True, backend=compatibility["backend"]
        )

        documentation=[]
        for path in paths:
            if path.name.lower()=="readme.md" and len(documentation)<2:
                with path.open(encoding="utf-8",errors="replace") as handle:
                    for number,line in enumerate(handle.read(4096).splitlines(),1):
                        if line.startswith("# "):
                            documentation.append(dict(file=path.relative_to(extract_dir).as_posix(),
                                line=number, snippet=line[:160],type="README_TITLE"))
                            break
        assessment = assess(analysis, compatibility)
        if analysis["skippedLibraries"]:
            ignored["likely JS libraries or bundles"] = len(analysis["skippedLibraries"])
        if analysis["pythonParseWarnings"]:
            ignored["Python parse errors"] = len(analysis["pythonParseWarnings"])
        analysis_ms = round(
            (perf_counter() - started) * 1000
        )

        extensions = {}

        languages = {}

        source_files = 0

        total_lines = 0


        for item in files:

            extension = item["extension"]

            extensions[extension] = (
                extensions.get(
                    extension,
                    0
                ) + 1
            )


            if item["isSourceCode"]:

                source_files += 1

                language = item["language"]

                languages[language] = (
                    languages.get(
                        language,
                        0
                    ) + 1
                )


                if item["lines"] is not None:

                    total_lines += item["lines"]


        result = {

            "status": "received",

            "engineVersion": ENGINE_VERSION,

            "projectName": Path(
                file.filename
            ).stem,

            "filesScanned": len(files),

            "sourceFiles": source_files,

            "totalLines": total_lines,

            "extensions": extensions,

            "languages": languages,

            "ignored": ignored,

            "ingestion": ingestion,

            "compatibility": compatibility,
            "assessment": assessment,
            "documentation": documentation,

            "analysisMs": analysis_ms,

            "files": files[:200],
            "analysis": analysis,
            "services": availability(),

            "message":
                "Project uploaded safely, relevant source extracted, compatibility detected and analysis completed."
        }

        sources = {path.relative_to(extract_dir).as_posix(): path.read_bytes()
                   for path in paths if path.suffix.lower() in JS_EXTENSIONS and path.relative_to(extract_dir).as_posix() not in analysis["skippedLibraries"]}
        scan = Scan(result, sources)
        for finding in analysis["findings"]:
            finding["repairSupported"] = bool(edits(scan, finding))
        return save_scan(result, sources)


# ---------------------------------------------------------
# USER INTERFACE
# ---------------------------------------------------------

@app.get("/")
def home():
    return FileResponse(STATIC_DIR / "index.html")
