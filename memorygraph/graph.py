"""Build the typed JSON graph consumed by the local viewer."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime

import networkx as nx

from .timeline import parse_timestamp


COLORS = {
    "MediaItem": "#6ee7ff",
    "Event": "#a78bfa",
    "Day": "#fbbf24",
    "Month": "#fb7185",
    "Year": "#f97316",
    "Topic": "#34d399",
    "Place": "#38bdf8",
}

HIERARCHY = {
    "Year": 1,
    "Month": 2,
    "Day": 3,
    "Event": 3,
    "Place": 4,
    "Topic": 4,
    "MediaItem": 5,
}


def _node(node_id: str, label: str, node_type: str, **properties) -> dict:
    return {
        "id": node_id,
        "label": label,
        "type": node_type,
        "color": COLORS.get(node_type, "#94a3b8"),
        "level": HIERARCHY.get(node_type, 5),
        **properties,
    }


def build_graph(items: list[dict], events: list[dict]) -> dict:
    nodes: dict[str, dict] = {}
    edges: list[dict] = []
    edge_keys: set[tuple[str, str, str]] = set()

    def add_edge(source: str, target: str, edge_type: str, confidence: str = "extracted") -> None:
        key = (source, target, edge_type)
        if key not in edge_keys:
            edges.append({"source": source, "target": target, "type": edge_type, "confidence": confidence})
            edge_keys.add(key)

    for event in events:
        nodes[event["id"]] = _node(
            event["id"],
            event["label"],
            "Event",
            count=event["count"],
            timestamp=event["start"],
            dominant_type=event.get("dominant_type", "photo"),
            topics=event.get("topics", []),
        )

    places_seen: dict[str, dict] = {}

    for item in items:
        media_id = item["id"]
        timestamp_str = item.get("timestamp")
        timestamp = parse_timestamp(timestamp_str)
        year = timestamp.strftime("%Y")
        month = timestamp.strftime("%Y-%m")
        day = timestamp.strftime("%Y-%m-%d")

        nodes[media_id] = _node(
            media_id,
            item.get("filename", "Media"),
            "MediaItem",
            media_type=item.get("media_type", "photo"),
            timestamp=timestamp_str,
            thumbnail=item.get("thumbnail"),
            gps=item.get("gps"),
            event_id=item.get("event_id"),
            topics=item.get("topics", []),
            camera=[item.get("camera_make"), item.get("camera_model")],
        )

        year_id, month_id, day_id = f"year:{year}", f"month:{month}", f"day:{day}"
        nodes.setdefault(year_id, _node(year_id, year, "Year", timestamp=timestamp_str, year_num=timestamp.year))
        nodes.setdefault(month_id, _node(month_id, timestamp.strftime("%B %Y"), "Month", timestamp=timestamp_str, year=year))
        nodes.setdefault(day_id, _node(day_id, timestamp.strftime("%d %b %Y"), "Day", timestamp=timestamp_str, month=month))
        
        add_edge(media_id, day_id, "CAPTURED_ON")
        add_edge(day_id, month_id, "IN_MONTH")
        add_edge(month_id, year_id, "IN_YEAR")

        if item.get("event_id"):
            add_edge(media_id, item["event_id"], "PART_OF_EVENT", "inferred")

        # GPS / Place nodes
        gps = item.get("gps")
        if gps and isinstance(gps, dict) and "latitude" in gps and "longitude" in gps:
            lat = round(gps["latitude"], 2)
            lng = round(gps["longitude"], 2)
            place_id = f"place:{lat}_{lng}"
            place_label = f"Location ({lat}°, {lng}°)"
            if place_id not in nodes:
                nodes[place_id] = _node(
                    place_id,
                    place_label,
                    "Place",
                    latitude=gps["latitude"],
                    longitude=gps["longitude"],
                    count=0,
                )
            nodes[place_id]["count"] = nodes[place_id].get("count", 0) + 1
            add_edge(media_id, place_id, "LOCATED_AT")

        for topic in item.get("topics", []):
            topic_id = f"topic:{topic.casefold()}"
            nodes.setdefault(topic_id, _node(topic_id, topic, "Topic"))
            add_edge(media_id, topic_id, "CONTAINS_TEXT")

    ordered = sorted(items, key=lambda item: (parse_timestamp(item.get("timestamp")), item["id"]))
    for left, right in zip(ordered, ordered[1:]):
        add_edge(left["id"], right["id"], "SEQUENCE")

    nx_graph = nx.Graph()
    nx_graph.add_nodes_from(nodes)
    nx_graph.add_edges_from((edge["source"], edge["target"]) for edge in edges)
    communities: dict[str, int] = defaultdict(int)
    if nx_graph.number_of_nodes():
        try:
            groups = nx.community.greedy_modularity_communities(nx_graph)
            for community_index, group in enumerate(groups):
                for node_id in group:
                    communities[node_id] = community_index
        except (ValueError, ZeroDivisionError):
            pass
    for node_id, value in nodes.items():
        value["community"] = communities[node_id]

    counts = defaultdict(int)
    for value in nodes.values():
        counts[value["type"]] += 1
    return {
        "schema_version": 1,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "nodes": list(nodes.values()),
        "edges": edges,
        "statistics": {"nodes": len(nodes), "edges": len(edges), "by_type": dict(counts)},
    }


