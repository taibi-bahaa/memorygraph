from __future__ import annotations

import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from desktop.server import MemoryGraphRequestHandler, MemoryGraphServer
from memorygraph.search import SearchIndex, cosine_similarity
from memorygraph.vision_pipeline import _parse_json_response, generate_embedding


class VisionPipelineAndSearchTests(unittest.TestCase):
    def test_parse_json_response_strips_markdown_fences(self) -> None:
        raw = '```json\n{"description": "Sunset over hills", "scene": "outdoor", "objects": ["hill", "sky"]}\n```'
        parsed = _parse_json_response(raw)
        self.assertEqual(parsed["description"], "Sunset over hills")
        self.assertEqual(parsed["scene"], "outdoor")
        self.assertEqual(parsed["objects"], ["hill", "sky"])

    def test_local_embedding_similarity_ranks_matching_text_higher(self) -> None:
        v_query = generate_embedding("sunset beach ocean waves")
        v_match = generate_embedding("golden sunset over the ocean beach")
        v_other = generate_embedding("python traceback syntax error invoice")
        self.assertEqual(len(v_query), 128)
        self.assertGreater(cosine_similarity(v_query, v_match), cosine_similarity(v_query, v_other))

    def test_fallback_search_index_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            idx = SearchIndex(Path(tmpdir) / "vectors")
            idx.use_lancedb = False
            idx.fallback_path = Path(tmpdir) / "fallback_index.json"
            items = [
                {
                    "id": "media:1",
                    "path": "/photos/tokyo.jpg",
                    "ai_description": "Neon street in Tokyo at night",
                    "ai_embedding": generate_embedding("Neon street in Tokyo at night"),
                },
                {
                    "id": "media:2",
                    "path": "/photos/receipt.png",
                    "ai_description": "Coffee shop receipt invoice total",
                    "ai_embedding": generate_embedding("Coffee shop receipt invoice total"),
                },
            ]
            idx.build_index(items)
            results = idx.search("Tokyo neon night", top_k=1)
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["id"], "media:1")


class LocalServerSecurityTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.output_dir = Path(self._tmp.name)
        (self.output_dir / "thumbs").mkdir(parents=True, exist_ok=True)
        (self.output_dir / "thumbs" / "ok.jpg").write_bytes(b"\xff\xd8\xff\xd9")
        (self.output_dir / "secret.txt").write_text("do not expose", encoding="utf-8")
        (self.output_dir / "index.json").write_text(
            json.dumps(
                {
                    "statistics": {"indexed": 1, "events": 0},
                    "items": [
                        {
                            "id": "media:abc",
                            "filename": "clip.mp4",
                            "path": str(self.output_dir / "clip.mp4"),
                            "ai_transcript": "Welcome to MemoryGraph open source",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        self._prev_env = os.environ.get("MEMORYGRAPH_OUTPUT_DIR")
        os.environ["MEMORYGRAPH_OUTPUT_DIR"] = str(self.output_dir)

        self.server = MemoryGraphServer(("127.0.0.1", 0), MemoryGraphRequestHandler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        if self._prev_env is None:
            os.environ.pop("MEMORYGRAPH_OUTPUT_DIR", None)
        else:
            os.environ["MEMORYGRAPH_OUTPUT_DIR"] = self._prev_env
        self._tmp.cleanup()

    def test_welcome_page_served_when_viewer_missing(self) -> None:
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/") as resp:
            self.assertEqual(resp.status, 200)
            body = resp.read().decode("utf-8")
            self.assertIn("Welcome to MemoryGraph", body)

    def test_search_includes_ai_transcript(self) -> None:
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/search?q=open%20source") as resp:
            self.assertEqual(resp.status, 200)
            results = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["id"], "media:abc")

    def test_thumbs_blocks_path_traversal(self) -> None:
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(f"http://127.0.0.1:{self.port}/thumbs/%2e%2e/secret.txt")
        self.assertIn(ctx.exception.code, (403, 404))


if __name__ == "__main__":
    unittest.main()
