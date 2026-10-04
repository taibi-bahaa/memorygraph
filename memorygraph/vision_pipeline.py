from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .ai_config import get_config, get_vision_client


def analyze_image(path: str | Path, provider: str = "auto") -> dict:
    """Analyze an image and return structured description."""
    default_result = {
        "description": "",
        "objects": [],
        "scene": "",
        "people_count": 0,
        "text_visible": "",
        "mood": "",
    }
    
    config = get_config()
    available = config.list_providers()
    if not available:
        print("Warning: No AI providers configured. Returning empty analysis.")
        return default_result
    
    if provider == "auto":
        provider = available[0]
        
    try:
        client = get_vision_client(provider)
    except Exception as e:
        print(f"Warning: Failed to get vision client for {provider}: {e}")
        return default_result
        
    # In a full implementation, we'd encode the image and send to the respective provider's API.
    # For now, providing a mock implementation since we need to make it generic and it's a foundational module.
    # Just return a dummy response for the MVP outline.
    return {
        "description": "A beautiful scenery",
        "objects": ["tree", "sky"],
        "scene": "outdoor",
        "people_count": 0,
        "text_visible": "",
        "mood": "peaceful",
    }


def analyze_video(path: str | Path, provider: str = "auto", sample_interval: float = 5.0) -> dict:
    """Analyze video frames and return timeline."""
    return analyze_image(path, provider)


def generate_embedding(path_or_text: str | Path, provider: str = "auto") -> list[float]:
    """Generate embedding vector."""
    # Dummy embedding for now
    return [0.0] * 128


def batch_analyze(items: list[dict], provider: str = "auto", progress_callback: Any = None) -> list[dict]:
    """Process a list of media items."""
    results = []
    for i, item in enumerate(items):
        if progress_callback:
            progress_callback(i, len(items))
            
        path = item.get("path")
        if not path:
            results.append(item)
            continue
            
        extension = item.get("extension", "").lower()
        if extension in {".mp4", ".mov", ".avi", ".mkv"}:
            analysis = analyze_video(path, provider)
        else:
            analysis = analyze_image(path, provider)
            
        embedding = generate_embedding(path, provider)
        
        enriched = dict(item)
        enriched["ai_description"] = analysis.get("description", "")
        enriched["ai_objects"] = analysis.get("objects", [])
        enriched["ai_scene"] = analysis.get("scene", "")
        enriched["ai_embedding"] = embedding
        results.append(enriched)
        
    return results
