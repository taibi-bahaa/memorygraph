"""Create lightweight Colab-ready bundles from a processed MemoryGraph library."""
from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path

from .audio import extract_audio, has_audio_track
from .video import extract_keyframes

class BundleBuilder:
    def __init__(self, index_path: str | Path, output_path: str | Path):
        self.index_path = Path(index_path)
        self.output_path = Path(output_path)
        
    def build(self, include_audio: bool = True, keyframe_interval: float = 5.0, max_keyframes: int = 60, progress_callback=None) -> Path:
        with open(self.index_path, "r", encoding="utf-8") as f:
            payload = json.load(f)
            
        items = payload.get("items", [])
        
        bundle_dir = self.output_path / "bundle"
        images_dir = bundle_dir / "images"
        keyframes_dir = bundle_dir / "keyframes"
        audio_dir = bundle_dir / "audio"
        
        for d in [bundle_dir, images_dir, keyframes_dir, audio_dir]:
            d.mkdir(parents=True, exist_ok=True)
        import concurrent.futures
        
        def process_item(item_info):
            i, item = item_info
            media_id = item.get("id", f"item_{i}").replace(":", "_")
            media_type = item.get("media_type")
            path = item.get("path")
            
            manifest_item = {
                "id": item.get("id"),
                "filename": item.get("filename", Path(path).name if path else ""),
                "media_type": media_type,
                "timestamp": item.get("timestamp"),
                "ocr_text": item.get("ocr_text", ""),
                "topics": item.get("topics", []),
                "keyframe_paths": [],
                "thumbnail_path": None,
                "audio_path": None
            }
            
            if media_type in ["photo", "screenshot"]:
                thumb_path = self.index_path.parent / "thumbs" / f"{media_id}.jpg"
                if thumb_path.exists():
                    dest_thumb = images_dir / f"{media_id}.jpg"
                    if not dest_thumb.exists():
                        try:
                            shutil.copy2(thumb_path, dest_thumb)
                        except Exception:
                            pass
                    manifest_item["thumbnail_path"] = f"images/{media_id}.jpg"
                    
            elif media_type == "video" and path and Path(path).exists():
                kf_dir = keyframes_dir / media_id
                audio_dest = audio_dir / f"{media_id}.mp3"
                
                # Single-pass fast extraction: keyframes + speech audio in one ffmpeg pass
                ffmpeg = shutil.which("ffmpeg")
                if ffmpeg:
                    kf_dir.mkdir(parents=True, exist_ok=True)
                    existing_frames = list(kf_dir.glob("frame_*.jpg"))
                    if not existing_frames:
                        cmd = [
                            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                            "-i", str(path),
                            "-t", "300",  # Sample up to first 5 minutes
                            "-map", "0:v:0",
                            "-vf", f"fps=1/{max(5.0, keyframe_interval)},scale=480:-2",
                            "-vframes", str(min(8, max_keyframes)),
                            "-q:v", "5",
                            str(kf_dir / "frame_%02d.jpg")
                        ]
                        if include_audio and not audio_dest.exists():
                            cmd.extend([
                                "-map", "0:a:0?",
                                "-acodec", "libmp3lame",
                                "-ar", "16000",
                                "-ac", "1",
                                "-b:a", "32k",
                                str(audio_dest)
                            ])
                        try:
                            import subprocess
                            subprocess.run(cmd, capture_output=True, timeout=30)
                        except Exception:
                            pass
                
                frames = sorted(str(p) for p in kf_dir.glob("frame_*.jpg"))
                manifest_item["keyframe_paths"] = [f"keyframes/{media_id}/{Path(p).name}" for p in frames]
                if audio_dest.exists() and audio_dest.stat().st_size > 100:
                    manifest_item["audio_path"] = f"audio/{media_id}.mp3"
                
                # Also include poster thumbnail if available
                thumb_path = self.index_path.parent / "thumbs" / f"{media_id}.jpg"
                if thumb_path.exists():
                    dest_thumb = images_dir / f"{media_id}.jpg"
                    if not dest_thumb.exists():
                        try:
                            shutil.copy2(thumb_path, dest_thumb)
                        except Exception:
                            pass
                    manifest_item["thumbnail_path"] = f"images/{media_id}.jpg"
                    
            return manifest_item

        # Execute with thread pool for high concurrency
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
            future_to_idx = {executor.submit(process_item, (i, it)): i for i, it in enumerate(items)}
            manifest_items = [None] * len(items)
            done_count = 0
            for future in concurrent.futures.as_completed(future_to_idx):
                idx = future_to_idx[future]
                try:
                    manifest_items[idx] = future.result()
                except Exception:
                    manifest_items[idx] = {"id": items[idx].get("id"), "media_type": items[idx].get("media_type")}
                done_count += 1
                if progress_callback:
                    progress_callback(done_count, len(items), items[idx].get("filename", items[idx].get("id")))

        manifest = {
            "metadata": {
                "total_items": len(items),
                "total_photos": sum(1 for x in manifest_items if x and x.get("media_type") in ["photo", "screenshot"]),
                "total_videos": sum(1 for x in manifest_items if x and x.get("media_type") == "video"),
                "created_at": payload.get("generated_at"),
                "source_root": payload.get("source_root")
            },
            "items": [m for m in manifest_items if m is not None]
        }
        
        bundle_dir.mkdir(parents=True, exist_ok=True)
        manifest_file = bundle_dir / "manifest.json"
        with open(manifest_file, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
            
        self.output_path.mkdir(parents=True, exist_ok=True)
        zip_path = self.output_path / "colab_bundle.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for file_path in bundle_dir.rglob("*"):
                if file_path.is_file():
                    zf.write(file_path, file_path.relative_to(bundle_dir))
                    
        return zip_path


def apply_enrichment(index_path: str | Path, enriched_path: str | Path) -> int:
    index_path = Path(index_path)
    with open(index_path, "r", encoding="utf-8") as f:
        payload = json.load(f)
        
    with open(enriched_path, "r", encoding="utf-8") as f:
        enriched_data = json.load(f)
        
    enriched_items = {item["id"]: item for item in enriched_data.get("items", []) if "id" in item}
    
    updated_count = 0
    for i, item in enumerate(payload.get("items", [])):
        if item.get("id") in enriched_items:
            enrichment = enriched_items[item["id"]]
            for key in ["ai_description", "ai_objects", "ai_scene", "ai_transcript", "ai_audio_tags", "ai_embedding"]:
                if key in enrichment:
                    item[key] = enrichment[key]
            updated_count += 1
            
    with open(index_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
        
    return updated_count
