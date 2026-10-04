"""Unit tests for audio extraction and bundling."""
from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from memorygraph.audio import extract_audio, has_audio_track
from memorygraph.bundler import apply_enrichment


class TestAudioExtraction(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_has_audio_track_returns_false_for_image(self):
        # Create a dummy image file
        image_path = self.temp_path / "dummy.jpg"
        image_path.write_bytes(b"dummy image content")
        
        # It should return False because it's an image, even if ffprobe runs
        self.assertFalse(has_audio_track(image_path))

    @patch("shutil.which")
    def test_extract_audio_missing_ffmpeg(self, mock_which):
        # Force shutil.which to return None for ffmpeg
        mock_which.return_value = None
        
        video_path = self.temp_path / "dummy.mp4"
        output_path = self.temp_path / "output.mp3"
        
        # Should gracefully return False without exception
        self.assertFalse(extract_audio(video_path, output_path))


class TestBundler(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_apply_enrichment_merges_fields(self):
        index_path = self.temp_path / "index.json"
        enriched_path = self.temp_path / "enriched_metadata.json"
        
        # Setup initial index with 2 items
        initial_index = {
            "items": [
                {"id": "media:1", "media_type": "photo", "filename": "1.jpg"},
                {"id": "media:2", "media_type": "video", "filename": "2.mp4"}
            ]
        }
        with open(index_path, "w", encoding="utf-8") as f:
            json.dump(initial_index, f)
            
        # Setup enriched data for item 1
        enriched_data = {
            "items": [
                {
                    "id": "media:1",
                    "ai_description": "A beautiful test photo",
                    "ai_objects": ["cat", "dog"],
                    "ai_scene": "indoor"
                }
            ]
        }
        with open(enriched_path, "w", encoding="utf-8") as f:
            json.dump(enriched_data, f)
            
        # Apply enrichment
        updated_count = apply_enrichment(index_path, enriched_path)
        
        self.assertEqual(updated_count, 1)
        
        # Verify the file was actually updated
        with open(index_path, "r", encoding="utf-8") as f:
            updated_index = json.load(f)
            
        items = updated_index.get("items", [])
        self.assertEqual(len(items), 2)
        
        # Check item 1 got the fields
        item1 = next(item for item in items if item["id"] == "media:1")
        self.assertEqual(item1.get("ai_description"), "A beautiful test photo")
        self.assertEqual(item1.get("ai_objects"), ["cat", "dog"])
        self.assertEqual(item1.get("ai_scene"), "indoor")
        
        # Check item 2 is unchanged
        item2 = next(item for item in items if item["id"] == "media:2")
        self.assertNotIn("ai_description", item2)
        self.assertNotIn("ai_objects", item2)
        self.assertNotIn("ai_scene", item2)

if __name__ == "__main__":
    unittest.main()
