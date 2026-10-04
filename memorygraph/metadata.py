"""Image metadata extraction with timestamp provenance."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    from PIL import ExifTags, Image
except ImportError:  # pragma: no cover - handled as an optional runtime error
    ExifTags = None
    Image = None


EXIF_DATE_KEYS = ("DateTimeOriginal", "DateTimeDigitized", "DateTime")


def _local_iso(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp).astimezone().isoformat(timespec="seconds")


def _parse_exif_datetime(value: Any, offset: str | None = None) -> str | None:
    if not value:
        return None
    text = value.decode(errors="replace") if isinstance(value, bytes) else str(value)
    text = text.strip().replace("\x00", "")
    for pattern in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            parsed = datetime.strptime(text, pattern)
            if offset and len(offset) >= 6:
                return parsed.isoformat(timespec="seconds") + offset
            return parsed.astimezone().isoformat(timespec="seconds")
        except ValueError:
            continue
    return None


def _ratio(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError, ZeroDivisionError):
        try:
            return float(value.numerator) / float(value.denominator)
        except (AttributeError, TypeError, ZeroDivisionError):
            return 0.0


def _gps_decimal(gps: dict) -> tuple[float, float] | None:
    def coordinate(values: Any, ref: Any) -> float | None:
        if not values or len(values) < 3:
            return None
        degrees, minutes, seconds = (_ratio(item) for item in values[:3])
        result = degrees + minutes / 60 + seconds / 3600
        ref_text = ref.decode(errors="ignore") if isinstance(ref, bytes) else str(ref)
        return -result if ref_text.upper() in {"S", "W"} else result

    latitude = coordinate(gps.get("GPSLatitude"), gps.get("GPSLatitudeRef"))
    longitude = coordinate(gps.get("GPSLongitude"), gps.get("GPSLongitudeRef"))
    if latitude is None or longitude is None:
        return None
    return latitude, longitude


def filesystem_metadata(path: str | Path) -> dict:
    media_path = Path(path)
    stat = media_path.stat()
    if hasattr(stat, "st_birthtime"):
        created = stat.st_birthtime
        source = "filesystem_birthtime"
    elif os.name == "nt":
        created = stat.st_ctime
        source = "filesystem_creation_time"
    else:
        created = stat.st_mtime
        source = "filesystem_modified_time"
    return {
        "timestamp": _local_iso(created),
        "timestamp_source": source,
        "file_created_at": _local_iso(created),
        "file_modified_at": _local_iso(stat.st_mtime),
    }


def extract_image_metadata(path: str | Path) -> dict:
    result = filesystem_metadata(path)
    result.update({"width": None, "height": None, "camera_make": None, "camera_model": None, "gps": None})
    if Image is None:
        result.setdefault("warnings", []).append("Pillow is unavailable; EXIF was not read")
        return result

    try:
        with Image.open(path) as image:
            result["width"], result["height"] = image.size
            exif = image.getexif()
            named: dict[str, Any] = {}
            if exif and ExifTags:
                named = {ExifTags.TAGS.get(key, str(key)): value for key, value in exif.items()}
            result["camera_make"] = str(named.get("Make", "")).strip() or None
            result["camera_model"] = str(named.get("Model", "")).strip() or None

            offset = named.get("OffsetTimeOriginal") or named.get("OffsetTime")
            for key in EXIF_DATE_KEYS:
                parsed = _parse_exif_datetime(named.get(key), str(offset) if offset else None)
                if parsed:
                    result["timestamp"] = parsed
                    result["timestamp_source"] = f"exif_{key}"
                    break

            gps_raw = None
            if hasattr(exif, "get_ifd"):
                try:
                    gps_raw = exif.get_ifd(34853)
                except (KeyError, TypeError):
                    gps_raw = None
            if gps_raw and ExifTags:
                gps_named = {ExifTags.GPSTAGS.get(key, str(key)): value for key, value in gps_raw.items()}
                decimal = _gps_decimal(gps_named)
                if decimal:
                    result["gps"] = {"latitude": round(decimal[0], 7), "longitude": round(decimal[1], 7)}
    except Exception as exc:  # corrupt/unsupported media should not abort a library scan
        result.setdefault("warnings", []).append(f"Image metadata: {exc}")
    return result

