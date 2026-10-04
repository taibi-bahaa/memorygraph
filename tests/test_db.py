from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from memorygraph.db import MemoryGraphDB


class TestMemoryGraphDB(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = Path(self.temp_dir) / "test.db"
        self.db = MemoryGraphDB(self.db_path)

    def tearDown(self) -> None:
        self.db.conn.close()
        shutil.rmtree(self.temp_dir)

    def test_schema_init(self) -> None:
        cur = self.db.conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in cur.fetchall()}
        self.assertTrue({"media", "events", "analysis_queue"}.issubset(tables))

    def test_upsert_and_get_media(self) -> None:
        item = {
            "id": "media:123",
            "path": "/fake/path.jpg",
            "media_type": "photo",
            "topics": ["nature", "sunset"]
        }
        self.db.upsert_media(item)
        
        retrieved = self.db.get_media("media:123")
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved["id"], "media:123")
        self.assertEqual(retrieved["media_type"], "photo")
        self.assertEqual(retrieved["topics"], ["nature", "sunset"])

    def test_queue_lifecycle(self) -> None:
        item = {"id": "m1", "path": "p1.jpg"}
        self.db.upsert_media(item)
        
        self.db.enqueue_analysis("m1")
        
        stats = self.db.get_queue_stats()
        self.assertEqual(stats.get("pending"), 1)
        
        items = self.db.dequeue_analysis(batch_size=1)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["id"], "m1")
        
        stats = self.db.get_queue_stats()
        self.assertEqual(stats.get("processing"), 1)
        
        self.db.complete_analysis("m1", {"ai_description": "A sunny day", "ai_objects": ["sun"]})
        
        stats = self.db.get_queue_stats()
        self.assertEqual(stats.get("done"), 1)
        
        retrieved = self.db.get_media("m1")
        self.assertEqual(retrieved["ai_description"], "A sunny day")
        self.assertEqual(retrieved["ai_objects"], ["sun"])

    def test_queue_fail(self) -> None:
        item = {"id": "m2", "path": "p2.jpg"}
        self.db.upsert_media(item)
        self.db.enqueue_analysis("m2")
        items = self.db.dequeue_analysis()
        self.assertEqual(len(items), 1)
        
        self.db.fail_analysis("m2", "some error")
        stats = self.db.get_queue_stats()
        self.assertEqual(stats.get("failed"), 1)
        
    def test_export_to_index(self) -> None:
        item = {"id": "m1", "path": "p1.jpg"}
        self.db.upsert_media(item)
        
        event = {"id": "e1", "label": "Vacation"}
        self.db.upsert_event(event)
        
        index = self.db.export_to_index()
        self.assertEqual(index["schema_version"], 1)
        self.assertEqual(len(index["items"]), 1)
        self.assertEqual(index["items"][0]["id"], "m1")
        self.assertEqual(len(index["events"]), 1)
        self.assertEqual(index["events"][0]["id"], "e1")

if __name__ == '__main__':
    unittest.main()
