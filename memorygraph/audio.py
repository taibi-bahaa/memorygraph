"""Audio extraction from video files for AI transcription."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

def has_audio_track(video_path: str | Path) -> bool:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return False
        
    command = [
        ffprobe, "-v", "error", "-select_streams", "a",
        "-show_entries", "stream=codec_name", "-of", "default=noprint_wrappers=1:nokey=1",
        str(video_path)
    ]
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=30, check=True)
        return bool(completed.stdout.strip())
    except (subprocess.SubprocessError, OSError):
        return False

def extract_audio(video_path: str | Path, output_path: str | Path, sample_rate: int = 16000, mono: bool = True) -> bool:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return False
        
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    
    channels = "1" if mono else "2"
    
    command = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(video_path), "-vn", "-acodec", "libmp3lame",
        "-ar", str(sample_rate), "-ac", channels, "-b:a", "32k",
        str(output)
    ]
    try:
        subprocess.run(command, capture_output=True, timeout=120, check=True)
        return output.exists() and output.stat().st_size > 0
    except (subprocess.SubprocessError, OSError):
        return False

def extract_audio_segment(video_path: str | Path, output_path: str | Path, start_seconds: float, duration_seconds: float, sample_rate: int = 16000) -> bool:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return False
        
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    
    command = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-ss", str(start_seconds), "-t", str(duration_seconds),
        "-i", str(video_path), "-vn", "-acodec", "libmp3lame",
        "-ar", str(sample_rate), "-ac", "1", "-b:a", "32k",
        str(output)
    ]
    try:
        subprocess.run(command, capture_output=True, timeout=120, check=True)
        return output.exists() and output.stat().st_size > 0
    except (subprocess.SubprocessError, OSError):
        return False
