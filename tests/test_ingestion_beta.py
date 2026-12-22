from pathlib import Path
from zipfile import ZipFile

import pytest
from fastapi import HTTPException

from ingestion import IngestionLimits, extract_relevant_source
from stack_detector import detect_stack
from analyzer import walk_project


def limits(**overrides):
    values = dict(
        max_upload_bytes=10 * 1024 * 1024,
        max_archive_entries=100,
        max_relevant_files=20,
        max_relevant_bytes=1024 * 1024,
        max_single_file_bytes=512 * 1024,
    )
    values.update(overrides)
    return IngestionLimits(**values)


def test_ingestion_skips_node_modules_before_relevant_budget(tmp_path):
    archive_path = tmp_path / "project.zip"
    with ZipFile(archive_path, "w") as archive:
        archive.writestr("demo/frontend/src/App.jsx", 'fetch("/api/health")')
        archive.writestr("demo/backend/server.js", 'const express = require("express")')
        # Larger than the relevant-source budget on its own; must be ignored.
        archive.writestr("demo/node_modules/big/index.js", "x" * (2 * 1024 * 1024))

    extract_dir = tmp_path / "out"
    extract_dir.mkdir()
    result = extract_relevant_source(archive_path, extract_dir, limits())

    assert result["relevantFiles"] == 2
    assert result["skipped"].get("node_modules") == 1
    assert (extract_dir / "demo/frontend/src/App.jsx").exists()
    assert not (extract_dir / "demo/node_modules/big/index.js").exists()


def test_ingestion_rejects_path_traversal(tmp_path):
    archive_path = tmp_path / "bad.zip"
    with ZipFile(archive_path, "w") as archive:
        archive.writestr("../escape.js", "alert(1)")

    extract_dir = tmp_path / "out"
    extract_dir.mkdir()

    with pytest.raises(HTTPException) as exc:
        extract_relevant_source(archive_path, extract_dir, limits())

    assert exc.value.status_code == 400


def test_stack_detector_reports_react_express_full_coverage(tmp_path):
    root = tmp_path / "project"
    (root / "frontend/src").mkdir(parents=True)
    (root / "backend").mkdir(parents=True)
    (root / "package.json").write_text(
        '{"dependencies":{"react":"latest","express":"latest","mongoose":"latest"}}'
    )
    (root / "frontend/src/App.tsx").write_text("export default function App(){}")
    (root / "backend/server.js").write_text("const express = require('express')")

    paths, _ = walk_project(root)
    detected = detect_stack(root, paths)

    assert detected["frontend"] == "React"
    assert detected["backend"] == "Express"
    assert detected["database"] == "MongoDB/Mongoose"
    assert detected["coverage"] == "full"
    assert detected["adapter"] == "express"


def test_stack_detector_marks_django_partial(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    (root / "manage.py").write_text("print('django')")
    (root / "settings.py").write_text("INSTALLED_APPS = []")

    paths, _ = walk_project(root)
    detected = detect_stack(root, paths)

    assert detected["backend"] == "Django"
    assert detected["coverage"] == "partial"
    assert detected["adapter"] == "generic"
