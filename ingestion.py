from __future__ import annotations

import os
import stat
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import BinaryIO
from zipfile import ZipFile

from fastapi import HTTPException

from analyzer import GENERATED_SUFFIXES, IGNORED_DIRS, SILENT_DIRS


MiB = 1024 * 1024


@dataclass(frozen=True)
class IngestionLimits:
    max_upload_bytes: int
    max_archive_entries: int
    max_relevant_files: int
    max_relevant_bytes: int
    max_single_file_bytes: int

    @classmethod
    def from_env(cls) -> "IngestionLimits":
        def mb(name: str, default: int) -> int:
            try:
                value = int(os.getenv(name, str(default)))
            except ValueError:
                value = default
            return max(1, value) * MiB

        def count(name: str, default: int) -> int:
            try:
                value = int(os.getenv(name, str(default)))
            except ValueError:
                value = default
            return max(1, value)

        return cls(
            # Large enough for real student repositories, but still bounded.
            max_upload_bytes=mb("TRACEGAP_MAX_UPLOAD_MB", 200),
            max_archive_entries=count("TRACEGAP_MAX_ARCHIVE_ENTRIES", 50000),
            # These budgets apply only after dependencies/build output are filtered.
            max_relevant_files=count("TRACEGAP_MAX_RELEVANT_FILES", 15000),
            max_relevant_bytes=mb("TRACEGAP_MAX_RELEVANT_MB", 80),
            max_single_file_bytes=mb("TRACEGAP_MAX_SINGLE_FILE_MB", 2),
        )


# Binary/media/generated assets do not help the current static relationship engine.
BINARY_SUFFIXES = {
    ".7z", ".a", ".apk", ".avi", ".bin", ".bmp", ".bz2", ".class",
    ".db", ".dll", ".dmg", ".doc", ".docx", ".eot", ".exe", ".gif",
    ".gz", ".ico", ".jar", ".jpeg", ".jpg", ".lockb", ".mov", ".mp3",
    ".mp4", ".o", ".obj", ".otf", ".pdf", ".png", ".pyc", ".rar",
    ".so", ".sqlite", ".sqlite3", ".tar", ".tgz", ".tif", ".tiff",
    ".ttf", ".wav", ".webm", ".webp", ".woff", ".woff2", ".xls",
    ".xlsx", ".zip",
}


def _parts(name: str) -> tuple[str, ...]:
    # ZIP paths are POSIX regardless of host OS.
    return tuple(part for part in PurePosixPath(name).parts if part not in ("", "."))


def _single_top_level_directory(members) -> str | None:
    first_parts = set()
    has_top_level_file = False
    for member in members:
        parts = _parts(member.filename)
        if not parts:
            continue
        first_parts.add(parts[0])
        if len(parts) == 1 and not member.is_dir():
            has_top_level_file = True
    if len(first_parts) == 1 and not has_top_level_file:
        return next(iter(first_parts))
    return None


def _is_symlink(member) -> bool:
    # Unix file type is stored in the upper 16 bits when present.
    mode = member.external_attr >> 16
    return bool(mode and stat.S_ISLNK(mode))


def classify_member(member, project_root_name: str | None) -> tuple[bool, str | None]:
    """Return (keep, reason_if_skipped) without touching the filesystem."""
    parts = _parts(member.filename)
    if not parts:
        return False, "empty entry"

    # Reject traversal/absolute paths before any filtering.
    if member.filename.startswith(("/", "\\")) or any(part == ".." for part in parts):
        raise HTTPException(400, f"Unsafe ZIP entry detected: {member.filename}")
    searchable_parts = parts
    if project_root_name and parts and parts[0] == project_root_name:
        searchable_parts = parts[1:]

    for part in searchable_parts[:-1] if not member.is_dir() else searchable_parts:
        if part in SILENT_DIRS:
            return False, "cache/metadata"
        if part in IGNORED_DIRS:
            return False, part

    # Ignored subtrees are never opened. Reject links in the remaining tree.
    if _is_symlink(member):
        raise HTTPException(400, f"Symbolic link in project source: {member.filename}. Remove the link from the ZIP or include the actual source file instead.")

    name = parts[-1]
    if name.startswith("._"):
        return False, "macOS metadata"
    if name.lower().endswith(GENERATED_SUFFIXES):
        return False, "generated files"
    if Path(name).suffix.lower() in BINARY_SUFFIXES:
        return False, "binary/media"

    return True, None


def safe_member_path(root: Path, member_name: str) -> Path:
    destination = (root / member_name).resolve()
    root_resolved = root.resolve()
    if destination != root_resolved and root_resolved not in destination.parents:
        raise HTTPException(400, f"Unsafe ZIP entry detected: {member_name}")
    return destination


def extract_relevant_source(zip_path: Path, extract_dir: Path, limits: IngestionLimits | None = None) -> dict:
    """Safely extract only application-owned/relevant files from an uploaded ZIP."""
    limits = limits or IngestionLimits.from_env()

    with ZipFile(zip_path, "r") as archive:
        members = archive.infolist()
        if len(members) > limits.max_archive_entries:
            raise HTTPException(
                413,
                f"Archive contains {len(members):,} entries; beta limit is {limits.max_archive_entries:,}.",
            )

        root_name = _single_top_level_directory(members)
        selected = []
        skipped: dict[str, int] = {}
        selected_bytes = 0
        selected_files = 0

        for member in members:
            keep, reason = classify_member(member, root_name)
            if not keep:
                if reason:
                    skipped[reason] = skipped.get(reason, 0) + (0 if member.is_dir() else 1)
                continue
            if member.is_dir():
                continue
            if member.file_size > limits.max_single_file_bytes:
                skipped["large file"] = skipped.get("large file", 0) + 1
                continue

            selected_files += 1
            selected_bytes += member.file_size

            if selected_files > limits.max_relevant_files:
                raise HTTPException(
                    413,
                    f"Project contains more than {limits.max_relevant_files:,} relevant files after dependency/build filtering.",
                )
            if selected_bytes > limits.max_relevant_bytes:
                mb = limits.max_relevant_bytes // MiB
                raise HTTPException(
                    413,
                    f"Relevant project source exceeds the {mb} MiB beta analysis budget after filtering dependencies/build output.",
                )
            selected.append(member)

        if not selected:
            raise HTTPException(400, "No analyzable project files remained after filtering the archive.")

        for member in selected:
            destination = safe_member_path(extract_dir, member.filename)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member, "r") as source, destination.open("wb") as target:
                while True:
                    chunk = source.read(1024 * 1024)
                    if not chunk:
                        break
                    target.write(chunk)

    return {
        "archiveEntries": len(members),
        "relevantFiles": selected_files,
        "relevantBytes": selected_bytes,
        "skipped": skipped,
        "projectRoot": root_name,
        "limits": {
            "maxUploadMiB": limits.max_upload_bytes // MiB,
            "maxArchiveEntries": limits.max_archive_entries,
            "maxRelevantFiles": limits.max_relevant_files,
            "maxRelevantMiB": limits.max_relevant_bytes // MiB,
            "maxSingleFileMiB": limits.max_single_file_bytes // MiB,
        },
    }
