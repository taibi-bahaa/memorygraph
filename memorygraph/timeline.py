"""Chronological sorting and deterministic time-gap event clustering."""

from __future__ import annotations

import hashlib
from collections import Counter
from datetime import datetime, timedelta


def parse_timestamp(value: str | None) -> datetime:
    if not value:
        return datetime(1970, 1, 1).astimezone()
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.astimezone()
    except (ValueError, TypeError, OverflowError):
        return datetime(1970, 1, 1).astimezone()


def cluster_events(items: list[dict], gap_hours: float = 3.0) -> list[dict]:
    if not items:
        return []
    ordered = sorted(items, key=lambda item: (parse_timestamp(item.get("timestamp")), item.get("path", "")))
    threshold = timedelta(hours=gap_hours)
    groups: list[list[dict]] = []
    current: list[dict] = []
    previous: datetime | None = None

    for item in ordered:
        timestamp = parse_timestamp(item.get("timestamp"))
        if current and previous is not None and timestamp - previous > threshold:
            groups.append(current)
            current = []
        current.append(item)
        previous = timestamp
    if current:
        groups.append(current)

    events: list[dict] = []
    for index, group in enumerate(groups, start=1):
        start = group[0]["timestamp"]
        end = group[-1]["timestamp"]
        digest = hashlib.sha1(f"{start}|{group[0]['id']}".encode("utf-8")).hexdigest()[:12]
        types = Counter(item["media_type"] for item in group)
        topics = Counter(topic for item in group for topic in item.get("topics", []))
        label_date = parse_timestamp(start).strftime("%d %b %Y, %H:%M")
        event = {
            "id": f"event:{digest}",
            "label": f"{label_date} · {len(group)} item{'s' if len(group) != 1 else ''}",
            "start": start,
            "end": end,
            "count": len(group),
            "media_ids": [item["id"] for item in group],
            "dominant_type": types.most_common(1)[0][0],
            "topics": [topic for topic, _ in topics.most_common(6)],
            "ordinal": index,
            "confidence": "inferred",
        }
        events.append(event)
        for item in group:
            item["event_id"] = event["id"]
    return events
