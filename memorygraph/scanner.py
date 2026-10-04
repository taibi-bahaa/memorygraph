"""Recursive media discovery and stable file hashing."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Iterable


IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff",
    ".heic", ".heif",
}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}
SUPPORTED_EXTENSIONS = IMAGE_EXTENSIONS | VIDEO_EXTENSIONS


def _is_hidden_relative(path: Path, root: Path) -> bool:
    try:
        parts = path.relative_to(root).parts
    except ValueError:
        return False
    return any(part.startswith(".") for part in parts)


def discover_media(
    root: str | Path,
    *,
    excluded_roots: Iterable[str | Path] = (),
) -> list[dict]:
    """Return deterministic file-stat records for supported media under *root*."""
    root_path = Path(root).expanduser().resolve()
    if not root_path.exists():
        raise FileNotFoundError(f"Media folder does not exist: {root_path}")
    if not root_path.is_dir():
        raise NotADirectoryError(f"Media source is not a folder: {root_path}")

    excluded = [Path(item).expanduser().resolve() for item in excluded_roots]
    records: list[dict] = []
    for current, directories, filenames in os.walk(root_path):
        current_path = Path(current)
        directories[:] = sorted(
            directory
            for directory in directories
            if not directory.startswith(".")
            and not any(
                (current_path / directory).resolve() == skip
                or skip in (current_path / directory).resolve().parents
                for skip in excluded
            )
        )
        for filename in sorted(filenames):
            if filename.startswith("."):
                continue
            path = current_path / filename
            extension = path.suffix.lower()
            if extension not in SUPPORTED_EXTENSIONS:
                continue
            try:
                stat = path.stat()
            except (OSError, PermissionError):
                continue
            records.append(
                {
                    "path": str(path.resolve()),
                    "relative_path": path.relative_to(root_path).as_posix(),
                    "filename": filename,
                    "extension": extension,
                    "size": stat.st_size,
                    "mtime_ns": stat.st_mtime_ns,
                    "fingerprint": f"{stat.st_size}:{stat.st_mtime_ns}",
                }
            )
    return records


def sha256_file(path: str | Path, chunk_size: int = 1024 * 1024, max_full_size: int = 64 * 1024 * 1024) -> str:
    """Compute content hash with retries and optimized fast-sampling for files > 64MB."""
    import time
    for attempt in range(3):
        try:
            p = Path(path)
            file_size = p.stat().st_size
            digest = hashlib.sha256()
            with p.open("rb") as handle:
                if file_size <= max_full_size:
                    while chunk := handle.read(chunk_size):
                        digest.update(chunk)
                else:
                    head_size = 8 * 1024 * 1024
                    tail_size = 8 * 1024 * 1024
                    digest.update(handle.read(head_size))
                    if file_size > head_size + tail_size:
                        handle.seek(-tail_size, os.SEEK_END)
                        digest.update(handle.read(tail_size))
                    digest.update(file_size.to_bytes(8, "big"))
            return digest.hexdigest()
        except OSError:
            if attempt == 2:
                raise
            time.sleep(1.0)
    return ""
