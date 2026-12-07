"""Command-line interface and incremental founder-MVP pipeline."""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from datetime import datetime
from pathlib import Path

from tqdm import tqdm

from . import __version__
from .classifier import classify_media
from .exporter import export_viewer
from .graph import build_graph
from .metadata import extract_image_metadata
from .ocr import OCRProcessor
from .scanner import IMAGE_EXTENSIONS, discover_media, sha256_file
from .timeline import cluster_events
from .video import extract_video_metadata, ffmpeg_available


def _read_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def _source_uri(path: str) -> str:
    try:
        return Path(path).resolve().as_uri()
    except Exception:
        try:
            return Path(path).as_uri()
        except Exception:
            normalized = str(path).replace("\\", "/")
            return f"file:///{normalized}"


def _process_record(record: dict, ocr: OCRProcessor) -> dict:
    import time
    for attempt in range(3):
        try:
            metadata = (
                extract_image_metadata(record["path"])
                if record["extension"] in IMAGE_EXTENSIONS
                else extract_video_metadata(record["path"])
            )
            item = {**record, **metadata}
            item["content_hash"] = sha256_file(record["path"])
            # Preserve separate copies that happen to contain identical bytes.
            identity_material = f"{item['content_hash']}|{item['relative_path']}"
            import hashlib

            item["id"] = "media:" + hashlib.sha1(identity_material.encode("utf-8")).hexdigest()[:20]
            media_type, confidence, reasons = classify_media(item)
            item.update(
                {
                    "media_type": media_type,
                    "classification_confidence": round(confidence, 3),
                    "classification_reasons": reasons,
                    "source_uri": _source_uri(item["path"]),
                    "ocr_text": "",
                    "topics": [],
                    "ocr_engine": "off",
                }
            )
            if media_type == "screenshot":
                item.update(ocr.extract(item["path"]))
                ocr_warning = item.pop("ocr_warning", None)
                if ocr_warning:
                    item.setdefault("warnings", []).append(ocr_warning)
            return item
        except (OSError, PermissionError) as exc:
            if attempt < 2:
                time.sleep(1.0)
            else:
                raise exc


def _processing_signature(args: argparse.Namespace, ocr: OCRProcessor) -> dict:
    return {
        "schema_version": 1,
        "ocr_requested": args.ocr,
        "ocr_engine": ocr.engine,
        "ocr_languages": args.ocr_languages,
    }


def run_scan(args: argparse.Namespace) -> int:
    source = Path(args.folder).expanduser().resolve()
    output = Path(args.output).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    ocr = OCRProcessor(args.ocr, [part.strip() for part in args.ocr_languages.split(",") if part.strip()])
    signature = _processing_signature(args, ocr)

    cache_path = output / "index.json"
    previous: dict = {}
    if cache_path.exists() and not args.force:
        try:
            candidate = _read_json(cache_path)
            if candidate.get("processing") == signature:
                previous = {item["path"]: item for item in candidate.get("items", [])}
        except (OSError, ValueError, KeyError):
            previous = {}

    print(f"MemoryGraph {__version__}")
    print(f"Source: {source}")
    print(f"Output: {output}")
    print(f"OCR: {ocr.engine} - {ocr.detail}")
    print(f"Video tools: {'available' if ffmpeg_available() else 'unavailable'}")
    records = discover_media(source, excluded_roots=[output])
    if args.max_files:
        records = records[: args.max_files]
    print(f"Discovered: {len(records)} supported media files")

    items: list[dict] = []
    reused = 0
    failures = 0
    for idx, record in enumerate(tqdm(records, desc="Indexing", unit="file")):
        cached = previous.get(record["path"])
        if cached and cached.get("fingerprint") == record["fingerprint"]:
            item = {**cached, **record}
            reused += 1
        else:
            try:
                item = _process_record(record, ocr)
            except Exception as exc:
                failures += 1
                ts = datetime.fromtimestamp(record.get("mtime_ns", 0) / 1e9).astimezone().isoformat() if record.get("mtime_ns") else datetime.now().astimezone().isoformat()
                item = {
                    **record,
                    "id": f"failed:{len(items)}",
                    "media_type": "video" if record["extension"] not in IMAGE_EXTENSIONS else "photo",
                    "timestamp": ts,
                    "timestamp_source": "filesystem_modified_time",
                    "source_uri": _source_uri(record["path"]),
                    "ocr_text": "",
                    "topics": [],
                    "warnings": [f"Indexing failed: {exc}"],
                }
        items.append(item)

        # Checkpoint every 300 items
        if (idx + 1) % 300 == 0:
            try:
                cp_payload = {
                    "schema_version": 1,
                    "app_version": __version__,
                    "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                    "source_root": str(source),
                    "processing": signature,
                    "items": items,
                }
                with (output / "index.json").open("w", encoding="utf-8") as f:
                    json.dump(cp_payload, f, ensure_ascii=False)
            except Exception:
                pass


    events = cluster_events(items, args.event_gap_hours)
    generated_at = datetime.now().astimezone().isoformat(timespec="seconds")
    index_payload = {
        "schema_version": 1,
        "app_version": __version__,
        "generated_at": generated_at,
        "source_root": str(source),
        "processing": signature,
        "statistics": {
            "discovered": len(records),
            "indexed": len(items),
            "reused": reused,
            "failed": failures,
            "events": len(events),
        },
        "items": items,
    }
    graph_payload = build_graph(items, events)
    artifacts = export_viewer(
        output,
        index_payload=index_payload,
        graph_payload=graph_payload,
        events=events,
        force_thumbnails=args.force,
    )
    print(f"Indexed: {len(items)} ({reused} reused, {failures} failed), events: {len(events)}")
    print(f"Viewer: {artifacts['viewer']}")
    if args.open:
        webbrowser.open(Path(artifacts["viewer"]).as_uri())
    return 0 if failures == 0 else 2


def run_export(args: argparse.Namespace) -> int:
    index_path = Path(args.index).expanduser().resolve()
    payload = _read_json(index_path)
    output = Path(args.output).expanduser().resolve() if args.output else index_path.parent
    items = payload.get("items", [])
    events = cluster_events(items, args.event_gap_hours)
    graph_payload = build_graph(items, events)
    artifacts = export_viewer(
        output,
        index_payload=payload,
        graph_payload=graph_payload,
        events=events,
        force_thumbnails=args.force_thumbnails,
    )
    print(f"Re-exported {len(items)} items to {artifacts['viewer']}")
    if args.open:
        webbrowser.open(Path(artifacts["viewer"]).as_uri())
    return 0


def run_analyze(args: argparse.Namespace) -> int:
    index_path = Path(args.index).expanduser().resolve()
    payload = _read_json(index_path)
    items = payload.get("items", [])
    
    from .vision_pipeline import batch_analyze
    from .search import SearchIndex
    
    print(f"Analyzing {len(items)} items...")
    enriched_items = batch_analyze(items, provider=args.provider)
    payload["items"] = enriched_items
    
    with open(index_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
        
    print("Saved enriched items.")
    
    if args.build_index:
        print("Building search index...")
        db_path = index_path.parent / "lancedb"
        idx = SearchIndex(db_path)
        idx.build_index(enriched_items)
        print("Search index built.")
        
    return 0


def run_search(args: argparse.Namespace) -> int:
    index_path = Path(args.index).expanduser().resolve()
    db_path = index_path.parent / "lancedb"
    
    from .search import SearchIndex
    idx = SearchIndex(db_path)
    
    results = idx.search(args.query, top_k=args.top_k)
    print(f"Found {len(results)} results:")
    for res in results:
        path = res.get("path", "")
        desc = res.get("ai_description", "")
        dist = res.get("_distance", 0.0)
        print(f"[{dist:.3f}] {path} - {desc}")
        
    return 0


def run_export_collection(args: argparse.Namespace) -> int:
    import shutil
    index_path = Path(args.index).expanduser().resolve()
    dest = Path(args.dest).expanduser().resolve()
    dest.mkdir(parents=True, exist_ok=True)
    
    payload = _read_json(index_path)
    items = payload.get("items", [])
    
    query = args.query.lower()
    copied = 0
    
    for item in items:
        text_corpus = []
        if "filename" in item: text_corpus.append(str(item["filename"]))
        if "path" in item: text_corpus.append(str(Path(item["path"]).name))
        if "ocr_text" in item: text_corpus.append(str(item["ocr_text"]))
        if "topics" in item and isinstance(item["topics"], list):
            text_corpus.extend(str(t) for t in item["topics"])
        if "timestamp" in item: text_corpus.append(str(item["timestamp"]))
        
        full_text = " ".join(text_corpus).lower()
        if query in full_text:
            src_path = Path(item["path"])
            if src_path.exists():
                shutil.copy2(src_path, dest / src_path.name)
                copied += 1
                
    print(f"Copied {copied} files to {dest}")
    return 0


def run_serve(args: argparse.Namespace) -> int:
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))
    try:
        from desktop.server import main as server_main
    except ImportError as e:
        print(f"Could not import desktop.server: {e}")
        return 1
        
    return server_main(args.port, args.output_dir)


def run_bundle(args: argparse.Namespace) -> int:
    from .bundler import BundleBuilder
    target = Path(args.target).expanduser().resolve()
    
    if target.is_dir():
        index_path = target / "index.json"
    else:
        index_path = target
        
    if not index_path.exists():
        print(f"Index not found: {index_path}", file=sys.stderr)
        return 1
        
    output_dir = index_path.parent
    builder = BundleBuilder(index_path, output_dir)
    
    with tqdm(desc="Bundling", unit="item") as pbar:
        def progress(current, total, filename):
            if pbar.total is None:
                pbar.total = total
            pbar.update(1)
            pbar.set_postfix(file=filename[:20])
            
        zip_path = builder.build(
            include_audio=not args.no_audio,
            keyframe_interval=args.keyframe_interval,
            max_keyframes=args.max_keyframes,
            progress_callback=progress
        )
        
    print(f"Bundle created: {zip_path} ({zip_path.stat().st_size / 1024 / 1024:.2f} MB)")
    return 0


def run_apply_ai(args: argparse.Namespace) -> int:
    from .bundler import apply_enrichment
    enriched_path = Path(args.enriched).expanduser().resolve()
    
    if args.index:
        index_path = Path(args.index).expanduser().resolve()
    else:
        index_path = enriched_path.parent / "index.json"
        
    if not index_path.exists():
        print(f"Index not found: {index_path}", file=sys.stderr)
        return 1
        
    count = apply_enrichment(index_path, enriched_path)
    print(f"Updated {count} items with AI metadata.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="memorygraph", description="Local-first media timeline and knowledge graph")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan = subparsers.add_parser("scan", help="Scan a media folder and build the viewer")
    scan.add_argument("folder", help="Root media folder")
    scan.add_argument("--output", default="output", help="Artifact folder (default: ./output)")
    scan.add_argument("--ocr", choices=["auto", "off", "easyocr", "pytesseract", "tesseract"], default="auto")
    scan.add_argument("--ocr-languages", default="en", help="Comma-separated OCR language codes")
    scan.add_argument("--event-gap-hours", type=float, default=3.0, help="Start a new event after this gap")
    scan.add_argument("--max-files", type=int, help="Limit discovery for a trial run")
    scan.add_argument("--force", action="store_true", help="Ignore index cache and rebuild thumbnails")
    scan.add_argument("--open", action="store_true", help="Open viewer after export")
    scan.set_defaults(func=run_scan)

    export = subparsers.add_parser("export", help="Rebuild graph and viewer from an existing index")
    export.add_argument("index", help="Path to index.json")
    export.add_argument("--output", help="Artifact folder (default: index folder)")
    export.add_argument("--event-gap-hours", type=float, default=3.0)
    export.add_argument("--force-thumbnails", action="store_true")
    export.add_argument("--open", action="store_true")
    export.set_defaults(func=run_export)

    analyze = subparsers.add_parser("analyze", help="Analyze media with AI vision")
    analyze.add_argument("index", help="Path to index.json")
    analyze.add_argument("--provider", default="auto", help="AI Provider (default: auto)")
    analyze.add_argument("--batch-size", type=int, default=10, help="Batch size")
    analyze.add_argument("--build-index", action="store_true", help="Build search index after analysis")
    analyze.set_defaults(func=run_analyze)

    search = subparsers.add_parser("search", help="Search media using semantic index")
    search.add_argument("index", help="Path to index.json (used to find db path)")
    search.add_argument("query", help="Search query text")
    search.add_argument("--top-k", type=int, default=10, help="Number of results to return")
    search.set_defaults(func=run_search)

    export_collection = subparsers.add_parser("export-collection", help="Export matching media to a folder")
    export_collection.add_argument("index", help="Path to index.json")
    export_collection.add_argument("--query", required=True, help="Keyword query to filter items")
    export_collection.add_argument("--dest", required=True, help="Destination folder path")
    export_collection.set_defaults(func=run_export_collection)

    bundle = subparsers.add_parser("bundle", help="Create a lightweight bundle for Colab")
    bundle.add_argument("target", help="Directory containing index.json or path to index.json")
    bundle.add_argument("--no-audio", action="store_true", help="Skip audio extraction")
    bundle.add_argument("--keyframe-interval", type=float, default=5.0, help="Seconds between keyframes")
    bundle.add_argument("--max-keyframes", type=int, default=60, help="Maximum number of keyframes per video")
    bundle.set_defaults(func=run_bundle)

    apply_ai = subparsers.add_parser("apply-ai", help="Apply enriched AI metadata to index")
    apply_ai.add_argument("enriched", help="Path to enriched_metadata.json")
    apply_ai.add_argument("--index", help="Path to index.json (optional, defaults to same dir)")
    apply_ai.set_defaults(func=run_apply_ai)

    serve = subparsers.add_parser("serve", help="Serve lightweight UI and API")
    serve.add_argument("output_dir", help="Artifact folder (output dir)")
    serve.add_argument("--port", type=int, default=9876, help="Port to run server on")
    serve.set_defaults(func=run_serve)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
    except (FileNotFoundError, NotADirectoryError, PermissionError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
