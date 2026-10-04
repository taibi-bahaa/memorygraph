from __future__ import annotations

import threading
import time
from typing import Any

from .db import MemoryGraphDB

try:
    from .vision_pipeline import batch_analyze
except ImportError:
    batch_analyze = None

class AnalysisWorker:
    """Background analysis worker that processes the queue."""

    def __init__(self, db: MemoryGraphDB, provider: str = 'auto', batch_size: int = 5, cooldown: float = 1.0):
        self.db = db
        self.provider = provider
        self.batch_size = batch_size
        self.cooldown = cooldown
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set()  # Set means not paused
        
        self.items_processed = 0
        self.errors = 0
        self.is_running = False

    def start(self) -> None:
        """Main loop: dequeue items, call vision_pipeline, write results back."""
        if not batch_analyze:
            print("Vision pipeline not available. Exiting worker.")
            return

        self.is_running = True
        self._stop_event.clear()
        print(f"Worker started (provider={self.provider}, batch={self.batch_size})")

        while not self._stop_event.is_set():
            self._pause_event.wait()  # Block if paused

            try:
                items = self.db.dequeue_analysis(batch_size=self.batch_size)
                if not items:
                    time.sleep(self.cooldown)
                    continue

                print(f"Worker processing {len(items)} items...")
                
                # Analyze
                results = batch_analyze(items, provider=self.provider)
                
                # Complete items
                for item, result in zip(items, results):
                    try:
                        self.db.complete_analysis(item["id"], result)
                        self.items_processed += 1
                    except Exception as e:
                        print(f"Error completing item {item['id']}: {e}")
                        self.db.fail_analysis(item["id"], str(e))
                        self.errors += 1

            except Exception as e:
                print(f"Worker error during processing: {e}")
                self.errors += 1

            time.sleep(self.cooldown)

        self.is_running = False
        print("Worker stopped.")

    def stop(self) -> None:
        """Set a threading Event to gracefully stop after current batch."""
        self._stop_event.set()

    def pause(self) -> None:
        """Pause processing."""
        self._pause_event.clear()

    def resume(self) -> None:
        """Resume processing."""
        self._pause_event.set()

    def status(self) -> dict[str, Any]:
        """Return current state, items processed, errors."""
        state = "stopped"
        if self.is_running:
            state = "paused" if not self._pause_event.is_set() else "running"

        stats = self.db.get_queue_stats()
        
        return {
            "state": state,
            "items_processed": self.items_processed,
            "errors": self.errors,
            "queue_pending": stats.get("pending", 0),
            "queue_processing": stats.get("processing", 0),
            "queue_done": stats.get("done", 0),
            "queue_failed": stats.get("failed", 0)
        }
