from __future__ import annotations

import base64
import hashlib
import json
import math
import mimetypes
import re
from pathlib import Path
from typing import Any

from .ai_config import get_config, get_vision_client

VISION_PROMPT = (
    "Analyze this image and respond ONLY with valid JSON (no markdown fences): "
    '{"description": "1-2 sentence description", '
    '"objects": ["visible", "objects"], '
    '"scene": "short scene category", '
    '"people_count": 0, '
    '"text_visible": "visible text or empty string", '
    '"mood": "overall mood"}'
)


def _default_analysis() -> dict[str, Any]:
    return {
        "description": "",
        "objects": [],
        "scene": "",
        "people_count": 0,
        "text_visible": "",
        "mood": "",
    }


def _parse_json_response(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        cleaned = "\n".join(lines[1:-1] if lines and lines[-1].strip() == "```" else lines[1:])
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return {**_default_analysis(), **parsed}
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}") + 1
        if start >= 0 and end > start:
            try:
                parsed = json.loads(cleaned[start:end])
                if isinstance(parsed, dict):
                    return {**_default_analysis(), **parsed}
            except json.JSONDecodeError:
                pass
    return {**_default_analysis(), "description": cleaned}


def _encode_image_base64(path: Path) -> tuple[str, str]:
    mime_type, _ = mimetypes.guess_type(str(path))
    mime_type = mime_type or "image/jpeg"
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return data, mime_type


def analyze_image(path: str | Path, provider: str = "auto") -> dict[str, Any]:
    """Analyze an image with the configured AI provider and return structured metadata."""
    image_path = Path(path)
    config = get_config()
    available = config.list_providers()
    if not available:
        print("Warning: No AI providers configured. Returning empty analysis.")
        return _default_analysis()

    if provider == "auto":
        provider = available[0]

    provider_cfg = config.get_provider(provider)
    try:
        client = get_vision_client(provider)
    except Exception as exc:
        print(f"Warning: Failed to get vision client for {provider}: {exc}")
        return _default_analysis()

    if not image_path.exists():
        print(f"Warning: Image not found for vision analysis: {image_path}")
        return _default_analysis()

    try:
        if provider in {"openai", "ollama"}:
            b64_data, mime_type = _encode_image_base64(image_path)
            default_model = "llava" if provider == "ollama" else "gpt-4o-mini"
            model_name = (provider_cfg.model_name if provider_cfg else None) or default_model
            response = client.chat.completions.create(
                model=model_name,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": VISION_PROMPT},
                            {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64_data}"}},
                        ],
                    }
                ],
                max_tokens=400,
            )
            content = response.choices[0].message.content or ""
            return _parse_json_response(content)

        if provider == "gemini":
            from PIL import Image

            with Image.open(image_path) as img:
                response = client.generate_content([VISION_PROMPT, img.convert("RGB")])
            return _parse_json_response(getattr(response, "text", "") or "")

        if provider == "anthropic":
            b64_data, mime_type = _encode_image_base64(image_path)
            model_name = (provider_cfg.model_name if provider_cfg else None) or "claude-3-5-sonnet-latest"
            response = client.messages.create(
                model=model_name,
                max_tokens=400,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image",
                                "source": {"type": "base64", "media_type": mime_type, "data": b64_data},
                            },
                            {"type": "text", "text": VISION_PROMPT},
                        ],
                    }
                ],
            )
            text_blocks = [block.text for block in response.content if getattr(block, "type", None) == "text"]
            return _parse_json_response("\n".join(text_blocks))
    except Exception as exc:
        print(f"Warning: Vision analysis failed for {image_path.name} ({provider}): {exc}")

    return _default_analysis()


def analyze_video(path: str | Path, provider: str = "auto", sample_interval: float = 5.0) -> dict[str, Any]:
    """Extract a representative frame from a video and analyze it."""
    import tempfile
    from .video import extract_video_thumbnail

    video_path = Path(path)
    with tempfile.TemporaryDirectory() as tmpdir:
        frame_path = Path(tmpdir) / "frame.jpg"
        if extract_video_thumbnail(video_path, frame_path):
            return analyze_image(frame_path, provider=provider)
    return _default_analysis()


def _local_hashed_embedding(text: str, dims: int = 128) -> list[float]:
    """Deterministic L2-normalized token & character trigram embedding for offline search."""
    vector = [0.0] * dims
    normalized = text.lower().strip()
    if not normalized:
        return vector

    tokens = re.findall(r"[a-z0-9\u00c0-\u024f\u0600-\u06ff]+", normalized)
    features: list[str] = []
    for token in tokens:
        features.append(f"w:{token}")
        if len(token) >= 3:
            for idx in range(len(token) - 2):
                features.append(f"g:{token[idx:idx + 3]}")

    for feat in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        bucket = int.from_bytes(digest[:4], "big") % dims
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vector[bucket] += sign

    norm = math.sqrt(sum(v * v for v in vector))
    if norm == 0.0:
        return vector
    return [round(v / norm, 6) for v in vector]


def generate_embedding(path_or_text: str | Path, provider: str = "auto", dims: int = 128) -> list[float]:
    """Generate a vector embedding for text or a media path."""
    text = str(path_or_text)
    return _local_hashed_embedding(text, dims=dims)


def batch_analyze(items: list[dict], provider: str = "auto", progress_callback: Any = None) -> list[dict]:
    """Process a list of media items and attach AI descriptions, tags, and embeddings."""
    results = []
    for i, item in enumerate(items):
        if progress_callback:
            progress_callback(i, len(items))

        path = item.get("path")
        if not path:
            results.append(item)
            continue

        extension = item.get("extension", "").lower()
        if extension in {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}:
            analysis = analyze_video(path, provider)
        else:
            analysis = analyze_image(path, provider)

        enriched = dict(item)
        enriched["ai_description"] = analysis.get("description", "")
        enriched["ai_objects"] = analysis.get("objects", [])
        enriched["ai_scene"] = analysis.get("scene", "")

        embed_parts = [
            enriched.get("filename", ""),
            enriched.get("ai_description", ""),
            enriched.get("ai_scene", ""),
            " ".join(enriched.get("ai_objects", [])),
            enriched.get("ocr_text", ""),
            " ".join(enriched.get("topics", [])),
        ]
        embed_text = " ".join(part for part in embed_parts if part).strip() or str(path)
        enriched["ai_embedding"] = generate_embedding(embed_text, provider)
        results.append(enriched)

    return results
