from __future__ import annotations

import json
import math
from pathlib import Path

from .vision_pipeline import generate_embedding

try:
    import lancedb
    LANCEDB_AVAILABLE = True
except ImportError:
    LANCEDB_AVAILABLE = False


def cosine_similarity(v1: list[float], v2: list[float]) -> float:
    dot = sum(a * b for a, b in zip(v1, v2))
    mag1 = math.sqrt(sum(a * a for a in v1))
    mag2 = math.sqrt(sum(b * b for b in v2))
    if mag1 == 0 or mag2 == 0:
        return 0.0
    return dot / (mag1 * mag2)


class SearchIndex:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.use_lancedb = LANCEDB_AVAILABLE
        self.fallback_path = self.db_path / "fallback_index.json"
        
        if self.use_lancedb:
            self.db = lancedb.connect(str(self.db_path))
            self.table_name = "media_items"
        else:
            self.db = None
            self.items: list[dict] = []
            if self.fallback_path.exists():
                try:
                    with open(self.fallback_path, "r", encoding="utf-8") as f:
                        self.items = json.load(f)
                except Exception:
                    pass

    def build_index(self, items: list[dict]) -> None:
        valid_items = [item for item in items if "ai_embedding" in item and item["ai_embedding"]]
        
        if not valid_items:
            return
            
        if self.use_lancedb:
            import pyarrow as pa
            
            # Prepare data for lancedb
            data = []
            for item in valid_items:
                data.append({
                    "id": item.get("id", ""),
                    "path": str(item.get("path", "")),
                    "vector": item["ai_embedding"],
                    "ai_description": item.get("ai_description", ""),
                })
                
            if self.table_name in self.db.table_names():
                self.db.drop_table(self.table_name)
            self.db.create_table(self.table_name, data=data)
        else:
            # Fallback
            self.items = valid_items
            with open(self.fallback_path, "w", encoding="utf-8") as f:
                json.dump(self.items, f)

    def search_by_vector(self, vector: list[float], top_k: int = 20) -> list[dict]:
        if self.use_lancedb:
            if self.table_name not in self.db.table_names():
                return []
            tbl = self.db.open_table(self.table_name)
            results = tbl.search(vector).limit(top_k).to_list()
            return results
        else:
            # Fallback brute-force search
            scored_items = []
            for item in self.items:
                emb = item.get("ai_embedding")
                if not emb:
                    continue
                score = cosine_similarity(vector, emb)
                scored_items.append((score, item))
            
            scored_items.sort(key=lambda x: x[0], reverse=True)
            results = []
            for score, item in scored_items[:top_k]:
                res = dict(item)
                res["_distance"] = 1.0 - score  # LanceDB returns distance
                results.append(res)
            return results

    def search(self, query_text: str, top_k: int = 20) -> list[dict]:
        vector = generate_embedding(query_text)
        return self.search_by_vector(vector, top_k)
