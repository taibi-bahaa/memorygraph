"""FFprobe metadata and representative video thumbnail extraction."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from .metadata import filesystem_metadata


def ffmpeg_available() -> bool:
    return bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def _iso_timestamp(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).isoformat(timespec="seconds")
    except ValueError:
        return None


def extract_video_metadata(path: str | Path) -> dict:
    result = filesystem_metadata(path)
    result.update({"width": None, "height": None, "duration": None, "codec": None})
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        result.setdefault("warnings", []).append("ffprobe is unavailable")
        return result
    command = [
        ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)
    ]
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=45, check=True)
        payload = json.loads(completed.stdout)
        streams = payload.get("streams", [])
        video_stream = next((stream for stream in streams if stream.get("codec_type") == "video"), {})
        format_data = payload.get("format", {})
        result["width"] = video_stream.get("width")
        result["height"] = video_stream.get("height")
        result["codec"] = video_stream.get("codec_name")
        duration = video_stream.get("duration") or format_data.get("duration")
        result["duration"] = round(float(duration), 3) if duration is not None else None
        tags = {**format_data.get("tags", {}), **video_stream.get("tags", {})}
        created = _iso_timestamp(tags.get("creation_time") or tags.get("com.apple.quicktime.creationdate"))
        if created:
            result["timestamp"] = created
            result["timestamp_source"] = "video_creation_time"
    except Exception as exc:
        result.setdefault("warnings", []).append(f"Video metadata: {exc}")
    return result


def extract_video_thumbnail(path: str | Path, destination: str | Path, duration: float | None = None) -> bool:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return False
    destination_path = Path(destination)
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    seek = max(0.0, min(10.0, (duration or 0) * 0.1))
    command = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{seek:.3f}",
        "-i", str(path), "-frames:v", "1", "-vf", "scale=480:-2:force_original_aspect_ratio=decrease",
        str(destination_path),
    ]
    try:
        subprocess.run(command, capture_output=True, timeout=90, check=True)
        return destination_path.exists() and destination_path.stat().st_size > 0
    except (subprocess.SubprocessError, OSError):
        return False


def extract_keyframes(video_path: str | Path, output_dir: str | Path, interval_seconds: float = 5.0, max_frames: int = 60, quality: int = 5) -> list[str]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return []
    
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    
    pattern = str(out_dir / "frame_%04d.jpg")
    command = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(video_path),
        "-vf", f"fps=1/{interval_seconds},scale=480:-2",
        "-vframes", str(max_frames),
        "-q:v", str(quality),
        pattern
    ]
    try:
        subprocess.run(command, capture_output=True, timeout=120, check=True)
        return sorted(str(p) for p in out_dir.glob("frame_*.jpg"))
    except (subprocess.SubprocessError, OSError):
        return sorted(str(p) for p in out_dir.glob("frame_*.jpg"))
