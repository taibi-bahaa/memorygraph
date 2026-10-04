# MemoryGraph Architecture

## Principles

- Local-first and inspectable
- Deterministic metadata before AI inference
- Confidence and provenance retained for timestamps and classifications
- Optional integrations fail softly
- Incremental indexing is the default

## Data flow

```text
media folders
    -> scanner + fingerprints
    -> metadata / classifier / OCR / FFprobe
    -> cached index.json
    -> temporal events + typed graph
    -> graph.json + thumbnails + timeline_graph.html
```

## Indexed media record

Each record contains a stable content hash, canonical source path, size and
modification fingerprint, type, dimensions, timestamp plus timestamp source,
optional GPS/device/video metadata, OCR text/topics, and processing warnings.

## Graph schema

Node types: `MediaItem`, `Event`, `Day`, `Month`, `Year`, `Topic`, and `Place`.

Edge types: `CAPTURED_ON`, `PART_OF_EVENT`, `CONTAINS_TEXT`, `SEQUENCE`,
`IN_MONTH`, `IN_YEAR`, and `LOCATED_AT`.

Event nodes are deterministic time-gap clusters in the MVP. Inferred relations
are labelled separately from extracted metadata so later models can be changed
without rewriting source facts.

## Viewer Architecture & Multi-Mode Visualization

The frontend viewer (`timeline_graph.html`) provides 4 primary views:
1. **Timeline Stream**: Chronological episodic timeline with event grouping and tags.
2. **Structured Knowledge Graph**: Multi-layout engine:
   - *🪐 Concentric Radial Orbit*: Central temporal rings with satellite media items.
   - *🚀 Timeline Journey Route*: Serpentine chronological transit line with event stations.
   - *🌌 Constellations*: Clustered Voronoi galaxy map grouped by community.
3. **World Map & Places**: Integrated Leaflet map with GPS marker clustering and fly-to location.
4. **Media Gallery**: Dense grid view with instant search across OCR text, filenames, and topics.

## Export model

The HTML contains its CSS, JavaScript, and graph/timeline data. Thumbnails remain
beside it in `thumbs/`, while original media is referenced by an absolute file
URI. A future explicit portable-export command can copy or embed selected media.

## Privacy and security

No network request is made by the Python pipeline or viewer. Paths and OCR text
are sensitive local index data and must not be published accidentally. Optional
future cloud features require per-action consent and a clear list of uploaded
artifacts.

