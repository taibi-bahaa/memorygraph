"""Media type classification (photo, screenshot, video)."""
from __future__ import annotations

import re
from pathlib import Path
from .scanner import IMAGE_EXTENSIONS, VIDEO_EXTENSIONS

SCREENSHOT_PATTERNS = [
    re.compile(r"screenshot", re.IGNORECASE),
    re.compile(r"screen\s*shot", re.IGNORECASE),
    re.compile(r"capture", re.IGNORECASE),
    re.compile(r"snip", re.IGNORECASE),
    re.compile(r"schermopname", re.IGNORECASE),
    re.compile(r"capture d'écran", re.IGNORECASE),
]


def classify_media(item: dict) -> tuple[str, float, list[str]]:
    """Classify media item as photo, screenshot, or video with confidence and reasons."""
    path = item.get("path", "")
    filename = item.get("filename") or Path(path).name
    ext = item.get("extension") or Path(path).suffix.lower()
    reasons: list[str] = []

    if ext in VIDEO_EXTENSIONS:
        return "video", 1.0, ["video container extension"]

    is_screenshot = False
    confidence = 0.5

    for pattern in SCREENSHOT_PATTERNS:
        if pattern.search(filename):
            reasons.append("screenshot-like filename")
            is_screenshot = True
            confidence = 0.85
            break

    camera_make = item.get("camera_make")
    camera_model = item.get("camera_model")

    if not camera_make and not camera_model:
        reasons.append("no EXIF camera make/model")
        if is_screenshot:
            confidence = min(0.95, confidence + 0.1)
    else:
        reasons.append(f"camera {camera_make} {camera_model}")
        return "photo", 0.95, reasons

    if is_screenshot:
        return "screenshot", round(confidence, 3), reasons

    return "photo", 0.7, ["standard image file"]
