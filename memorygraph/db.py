from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

class MemoryGraphDB:
    """SQLite database layer for persistent, incremental caching."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self.init_schema()

    def init_schema(self) -> None:
        """Create tables if they don't exist."""
        with self.conn:
            self.conn.executescript('''
                CREATE TABLE IF NOT EXISTS media (
                    id TEXT PRIMARY KEY,
                    filename TEXT,
                    relative_path TEXT,
                    content_hash TEXT,
                    timestamp TEXT,
                    media_type TEXT,
                    source_uri TEXT,
                    thumbnail TEXT,
                    ocr_text TEXT,
                    topics TEXT,
                    gps_lat REAL,
                    gps_lng REAL,
                    camera_make TEXT,
                    camera_model TEXT,
                    width INT,
                    height INT,
                    duration REAL,
                    classification_confidence REAL,
                    ai_description TEXT,
                    ai_objects TEXT,
                    ai_scene TEXT,
                    ai_embedding BLOB,
                    event_id TEXT,
                    created_at TEXT,
                    updated_at TEXT
                );

                CREATE TABLE IF NOT EXISTS events (
                    id TEXT PRIMARY KEY,
                    label TEXT,
                    start_time TEXT,
                    end_time TEXT,
                    count INT,
                    dominant_type TEXT,
                    topics TEXT,
                    media_ids TEXT
                );

                CREATE TABLE IF NOT EXISTS analysis_queue (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    media_id TEXT,
                    status TEXT DEFAULT 'pending',
                    priority INT DEFAULT 0,
                    error_msg TEXT,
                    created_at TEXT,
                    completed_at TEXT
                );
            ''')

    def upsert_media(self, item: dict[str, Any]) -> None:
        """INSERT OR REPLACE a media record from the existing item dict format."""
        sql = '''
            INSERT OR REPLACE INTO media (
                id, filename, relative_path, content_hash, timestamp, media_type,
                source_uri, thumbnail, ocr_text, topics, gps_lat, gps_lng,
                camera_make, camera_model, width, height, duration,
                classification_confidence, ai_description, ai_objects,
                ai_scene, event_id, created_at, updated_at
            ) VALUES (
                :id, :filename, :relative_path, :content_hash, :timestamp, :media_type,
                :source_uri, :thumbnail, :ocr_text, :topics, :gps_lat, :gps_lng,
                :camera_make, :camera_model, :width, :height, :duration,
                :classification_confidence, :ai_description, :ai_objects,
                :ai_scene, :event_id, :created_at, :updated_at
            )
        '''
        
        # Prepare parameters, taking care of JSON serialization for lists/dicts
        params = {
            "id": item.get("id"),
            "filename": item.get("filename") or (Path(item["path"]).name if "path" in item else None),
            "relative_path": item.get("relative_path"),
            "content_hash": item.get("content_hash"),
            "timestamp": item.get("timestamp"),
            "media_type": item.get("media_type"),
            "source_uri": item.get("source_uri"),
            "thumbnail": item.get("thumbnail"),
            "ocr_text": item.get("ocr_text"),
            "topics": json.dumps(item.get("topics", [])),
            "gps_lat": item.get("gps_lat"),
            "gps_lng": item.get("gps_lng"),
            "camera_make": item.get("camera_make"),
            "camera_model": item.get("camera_model"),
            "width": item.get("width"),
            "height": item.get("height"),
            "duration": item.get("duration"),
            "classification_confidence": item.get("classification_confidence"),
            "ai_description": item.get("ai_description"),
            "ai_objects": json.dumps(item.get("ai_objects", [])),
            "ai_scene": item.get("ai_scene"),
            "event_id": item.get("event_id"),
            "created_at": item.get("created_at"),
            "updated_at": item.get("updated_at")
        }
        with self.conn:
            self.conn.execute(sql, params)

    def upsert_event(self, event: dict[str, Any]) -> None:
        """INSERT OR REPLACE an event."""
        sql = '''
            INSERT OR REPLACE INTO events (
                id, label, start_time, end_time, count, dominant_type, topics, media_ids
            ) VALUES (
                :id, :label, :start_time, :end_time, :count, :dominant_type, :topics, :media_ids
            )
        '''
        params = {
            "id": event.get("id"),
            "label": event.get("label"),
            "start_time": event.get("start_time"),
            "end_time": event.get("end_time"),
            "count": event.get("count"),
            "dominant_type": event.get("dominant_type"),
            "topics": json.dumps(event.get("topics", [])),
            "media_ids": json.dumps(event.get("media_ids", []))
        }
        with self.conn:
            self.conn.execute(sql, params)

    def _row_to_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        """Convert a SQLite row to a Python dictionary, parsing JSON fields."""
        d = dict(row)
        for json_field in ("topics", "ai_objects", "media_ids"):
            if json_field in d and d[json_field] is not None:
                try:
                    d[json_field] = json.loads(d[json_field])
                except json.JSONDecodeError:
                    d[json_field] = []
        return d

    def get_media(self, media_id: str) -> dict[str, Any] | None:
        """Get a single media record by ID."""
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM media WHERE id = ?", (media_id,))
        row = cur.fetchone()
        return self._row_to_dict(row) if row else None

    def get_all_media(self) -> list[dict[str, Any]]:
        """Get all media records."""
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM media")
        return [self._row_to_dict(row) for row in cur.fetchall()]

    def get_unanalyzed_media(self) -> list[dict[str, Any]]:
        """Get items not yet in analysis_queue with status 'done'."""
        sql = '''
            SELECT m.* FROM media m
            LEFT JOIN analysis_queue aq ON m.id = aq.media_id AND aq.status = 'done'
            WHERE aq.id IS NULL
        '''
        cur = self.conn.cursor()
        cur.execute(sql)
        return [self._row_to_dict(row) for row in cur.fetchall()]

    def enqueue_analysis(self, media_id: str, priority: int = 0) -> None:
        """Add a media item to the analysis queue."""
        from datetime import datetime
        with self.conn:
            self.conn.execute('''
                INSERT INTO analysis_queue (media_id, status, priority, created_at)
                VALUES (?, 'pending', ?, ?)
            ''', (media_id, priority, datetime.now().isoformat()))

    def dequeue_analysis(self, batch_size: int = 1) -> list[dict[str, Any]]:
        """Atomically set status to 'processing' and return items."""
        sql_select = '''
            SELECT media_id FROM analysis_queue 
            WHERE status IN ('pending', 'failed')
            ORDER BY priority DESC, created_at ASC 
            LIMIT ?
        '''
        with self.conn:
            cur = self.conn.cursor()
            cur.execute(sql_select, (batch_size,))
            media_ids = [row[0] for row in cur.fetchall()]
            
            if not media_ids:
                return []
                
            placeholders = ','.join('?' * len(media_ids))
            self.conn.execute(f'''
                UPDATE analysis_queue 
                SET status = 'processing' 
                WHERE media_id IN ({placeholders})
            ''', media_ids)
            
            # Fetch full media details
            cur.execute(f"SELECT * FROM media WHERE id IN ({placeholders})", media_ids)
            return [self._row_to_dict(row) for row in cur.fetchall()]

    def complete_analysis(self, media_id: str, result: dict[str, Any]) -> None:
        """Update media record with AI results and mark queue item as 'done'."""
        from datetime import datetime
        now = datetime.now().isoformat()
        
        # Merge result into media table
        ai_desc = result.get("ai_description")
        ai_objs = json.dumps(result.get("ai_objects", []))
        ai_scene = result.get("ai_scene")
        
        with self.conn:
            self.conn.execute('''
                UPDATE media 
                SET ai_description = ?, ai_objects = ?, ai_scene = ?, updated_at = ?
                WHERE id = ?
            ''', (ai_desc, ai_objs, ai_scene, now, media_id))
            
            self.conn.execute('''
                UPDATE analysis_queue 
                SET status = 'done', completed_at = ?
                WHERE media_id = ?
            ''', (now, media_id))

    def fail_analysis(self, media_id: str, error: str) -> None:
        """Mark queue item as 'failed' with error message."""
        with self.conn:
            self.conn.execute('''
                UPDATE analysis_queue 
                SET status = 'failed', error_msg = ?
                WHERE media_id = ?
            ''', (error, media_id))

    def get_queue_stats(self) -> dict[str, int]:
        """Return counts by status."""
        cur = self.conn.cursor()
        cur.execute("SELECT status, COUNT(*) FROM analysis_queue GROUP BY status")
        counts = {row[0]: row[1] for row in cur.fetchall()}
        return counts

    def export_to_index(self) -> dict[str, Any]:
        """Export all media and events into the standard index.json format."""
        import datetime
        from . import __version__
        
        items = self.get_all_media()
        
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM events")
        events = [self._row_to_dict(row) for row in cur.fetchall()]
        
        generated_at = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        
        return {
            "schema_version": 1,
            "app_version": __version__,
            "generated_at": generated_at,
            "statistics": {
                "indexed": len(items),
                "events": len(events)
            },
            "items": items,
            "events": events
        }
