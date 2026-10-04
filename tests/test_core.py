from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image

from memorygraph.classifier import classify_media
from memorygraph.graph import build_graph
from memorygraph.metadata import extract_image_metadata
from memorygraph.ocr import OCRProcessor
from memorygraph.scanner import discover_media, sha256_file
from memorygraph.timeline import cluster_events


class ScannerAndMetadataTests(unittest.TestCase):
    def test_discovery_metadata_and_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            picture = root / "photo.jpg"
            Image.new("RGB", (40, 30), "red").save(picture)
            (root / "ignore.txt").write_text("not media", encoding="utf-8")

            records = discover_media(root)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["filename"], "photo.jpg")
            self.assertEqual(len(sha256_file(picture)), 64)
            metadata = extract_image_metadata(picture)
            self.assertEqual((metadata["width"], metadata["height"]), (40, 30))
            self.assertTrue(metadata["timestamp"])


class ClassificationTests(unittest.TestCase):
    def test_screenshot_filename_is_explainable(self):
        media_type, confidence, reasons = classify_media(
            {
                "path": "Screenshot 2026-08-21.png",
                "filename": "Screenshot 2026-08-21.png",
                "extension": ".png",
                "camera_make": None,
                "camera_model": None,
            }
        )
        self.assertEqual(media_type, "screenshot")
        self.assertGreater(confidence, 0.8)
        self.assertIn("screenshot-like filename", reasons)

    def test_tesseract_language_aliases(self):
        processor = OCRProcessor("off", ["en", "ar", "fra"])
        self.assertEqual(processor._tesseract_language_string(), "eng+ara+fra")


class TimelineAndGraphTests(unittest.TestCase):
    def _item(self, index: int, when: datetime, media_type: str = "photo") -> dict:
        return {
            "id": f"media:{index}",
            "path": f"/tmp/{index}.jpg",
            "filename": f"{index}.jpg",
            "timestamp": when.isoformat(),
            "media_type": media_type,
            "topics": ["receipt"] if index == 1 else [],
            "thumbnail": None,
        }

    def test_event_gap_and_graph_schema(self):
        start = datetime(2026, 8, 21, 9, tzinfo=timezone.utc)
        items = [
            self._item(1, start, "screenshot"),
            self._item(2, start + timedelta(hours=1)),
            self._item(3, start + timedelta(hours=8)),
        ]
        items[1]["gps"] = {"latitude": 48.8566, "longitude": 2.3522}
        events = cluster_events(items, gap_hours=3)
        self.assertEqual([event["count"] for event in events], [2, 1])
        graph = build_graph(items, events)
        node_types = {node["type"] for node in graph["nodes"]}
        edge_types = {edge["type"] for edge in graph["edges"]}
        self.assertTrue({"MediaItem", "Event", "Day", "Month", "Year", "Topic", "Place"} <= node_types)
        self.assertTrue({"CAPTURED_ON", "PART_OF_EVENT", "CONTAINS_TEXT", "SEQUENCE", "LOCATED_AT"} <= edge_types)


if __name__ == "__main__":
    unittest.main()
