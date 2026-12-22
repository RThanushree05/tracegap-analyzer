from __future__ import annotations

import json
from pathlib import Path


JS_EXTENSIONS = {".js", ".jsx", ".ts", ".tsx"}
PYTHON_EXTENSIONS = {".py"}
JAVA_EXTENSIONS = {".java", ".kt", ".kts"}
DART_EXTENSIONS = {".dart"}


def _load_package_json(paths: list[Path]) -> list[dict]:
    packages = []
    for path in paths:
        if path.name != "package.json":
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
            if isinstance(data, dict):
                packages.append(data)
        except Exception:
            continue
    return packages



def _sniff_text(paths: list[Path], extensions: set[str], max_files: int = 80, max_chars: int = 20000) -> str:
    chunks = []
    count = 0
    for path in paths:
        if path.suffix.lower() not in extensions:
            continue
        try:
            chunks.append(path.read_text(encoding="utf-8", errors="replace")[:max_chars])
        except Exception:
            continue
        count += 1
        if count >= max_files:
            break
    return "\n".join(chunks).lower()

def detect_stack(project_dir: Path, paths: list[Path]) -> dict:
    extensions: dict[str, int] = {}
    names = {path.name.lower() for path in paths}
    rels = {path.relative_to(project_dir).as_posix().lower() for path in paths}

    for path in paths:
        ext = path.suffix.lower()
        if ext:
            extensions[ext] = extensions.get(ext, 0) + 1

    packages = _load_package_json(paths)
    js_text = _sniff_text(paths, JS_EXTENSIONS)
    py_text = _sniff_text(paths, PYTHON_EXTENSIONS)
    dependencies: set[str] = set()
    for package in packages:
        for key in ("dependencies", "devDependencies"):
            if isinstance(package.get(key), dict):
                dependencies.update(package[key])

    languages = []
    if any(ext in extensions for ext in JS_EXTENSIONS):
        if ".ts" in extensions or ".tsx" in extensions:
            languages.append("TypeScript")
        if ".js" in extensions or ".jsx" in extensions:
            languages.append("JavaScript")
    if any(ext in extensions for ext in PYTHON_EXTENSIONS):
        languages.append("Python")
    if any(ext in extensions for ext in JAVA_EXTENSIONS):
        languages.append("Java/Kotlin")
    if any(ext in extensions for ext in DART_EXTENSIONS):
        languages.append("Dart")

    frontend = None
    if "next" in dependencies:
        frontend = "Next.js"
    elif "react" in dependencies or ".jsx" in extensions or ".tsx" in extensions or "from 'react'" in js_text or 'from "react"' in js_text:
        frontend = "React"
    elif "vue" in dependencies:
        frontend = "Vue"
    elif "@angular/core" in dependencies:
        frontend = "Angular"
    elif "svelte" in dependencies:
        frontend = "Svelte"
    elif "flutter" in names or any(path.endswith("pubspec.yaml") for path in rels):
        frontend = "Flutter"

    backend = None
    if "express" in dependencies or 'require("express")' in js_text or "require('express')" in js_text or "from 'express'" in js_text or 'from "express"' in js_text:
        backend = "Express"
    elif "@nestjs/core" in dependencies:
        backend = "NestJS"
    elif "fastapi" in names or any("fastapi" in path for path in rels) or "from fastapi import" in py_text or "import fastapi" in py_text:
        backend = "FastAPI"
    elif "manage.py" in names or any(path.endswith("settings.py") for path in rels):
        backend = "Django"
    elif "pom.xml" in names or "build.gradle" in names or "build.gradle.kts" in names:
        backend = "Spring/Java (possible)"

    database = None
    if "mongoose" in dependencies:
        database = "MongoDB/Mongoose"
    elif "@prisma/client" in dependencies or "prisma" in dependencies:
        database = "Prisma"
    elif "sequelize" in dependencies:
        database = "Sequelize"
    elif "typeorm" in dependencies:
        database = "TypeORM"

    # Current deterministic relationship engine is specifically implemented for
    # JS/TS HTTP calls + Express routes. Other stacks are reported honestly.
    if backend == "Express":
        coverage = "full"
        adapter = "express"
        message = "Full beta coverage for supported JavaScript/TypeScript + Express relationship patterns."
        supported_checks = [
            "axios/fetch request extraction",
            "Express routes and mounted routers",
            "route-to-handler mapping",
            "selected handler/service/model relationships",
            "API path and HTTP method mismatches",
            "possible hollow implementations",
        ]
        unsupported_checks = [
            "complete business-logic correctness",
            "runtime behavior",
            "complete authorization/security verification",
        ]
    elif backend in {"FastAPI", "Django", "Spring/Java (possible)", "NestJS"}:
        coverage = "partial"
        adapter = "generic"
        message = f"{backend} detected. Project discovery is available, but deterministic route-chain verification for this framework is not enabled yet."
        supported_checks = ["project/source discovery", "language/framework detection"]
        unsupported_checks = ["framework route-chain verification", "integrity conclusion for unsupported checks"]
    else:
        js_or_ts = any(ext in extensions for ext in JS_EXTENSIONS)
        coverage = "partial" if js_or_ts else "unsupported"
        adapter = "generic"
        message = (
            "JavaScript/TypeScript source detected, but no supported Express backend was identified. Analysis may be partial."
            if js_or_ts
            else "TraceGap could inspect the project structure, but this stack is outside the current deterministic analyzer coverage."
        )
        supported_checks = ["project/source discovery"]
        unsupported_checks = ["full feature-chain verification"]

    return {
        "coverage": coverage,
        "adapter": adapter,
        "languages": languages,
        "frontend": frontend,
        "backend": backend,
        "database": database,
        "message": message,
        "supportedChecks": supported_checks,
        "unsupportedChecks": unsupported_checks,
    }
