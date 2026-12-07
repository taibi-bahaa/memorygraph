"""Artifact and thumbnail export for the offline MemoryGraph viewer."""

from __future__ import annotations

import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

try:
    from PIL import Image, ImageOps
except ImportError:  # pragma: no cover
    Image = None
    ImageOps = None

from .video import extract_video_thumbnail


def _enable_heif() -> None:
    try:
        from pillow_heif import register_heif_opener

        register_heif_opener()
    except ImportError:
        pass


def create_thumbnail(item: dict, output_directory: Path, force: bool = False) -> str | None:
    thumbnails = output_directory / "thumbs"
    thumbnails.mkdir(parents=True, exist_ok=True)
    destination = thumbnails / f"{item['id'].replace(':', '_')}.jpg"
    relative = destination.relative_to(output_directory).as_posix()
    if destination.exists() and not force:
        return relative

    if item.get("media_type") == "video":
        return relative if extract_video_thumbnail(item["path"], destination, item.get("duration")) else None
    if Image is None:
        return None
    try:
        _enable_heif()
        with Image.open(item["path"]) as image:
            if ImageOps:
                image = ImageOps.exif_transpose(image)
            image.seek(0)
            image.thumbnail((480, 360))
            if image.mode not in {"RGB", "L"}:
                background = Image.new("RGB", image.size, "#111827")
                if "A" in image.getbands():
                    background.paste(image, mask=image.getchannel("A"))
                else:
                    background.paste(image)
                image = background
            elif image.mode == "L":
                image = image.convert("RGB")
            image.save(destination, "JPEG", quality=82, optimize=True)
        return relative
    except Exception as exc:
        item.setdefault("warnings", []).append(f"Thumbnail: {exc}")
        return None


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)


def export_viewer(
    output_directory: str | Path,
    *,
    index_payload: dict,
    graph_payload: dict,
    events: list[dict],
    force_thumbnails: bool = False,
) -> dict:
    output = Path(output_directory).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    for item in index_payload["items"]:
        item["thumbnail"] = create_thumbnail(item, output, force=force_thumbnails)

    write_json(output / "index.json", index_payload)
    # Rebuild node thumbnail properties after thumbnail creation.
    thumbnails = {item["id"]: item.get("thumbnail") for item in index_payload["items"]}
    for node in graph_payload["nodes"]:
        if node["type"] == "MediaItem":
            node["thumbnail"] = thumbnails.get(node["id"])
    write_json(output / "graph.json", graph_payload)

    candidate_dirs = [
        Path(__file__).resolve().parent / "templates",
        Path(__file__).resolve().parent.parent / "templates",
    ]
    template_directory = next((d for d in candidate_dirs if (d / "timeline_graph.html").exists()), candidate_dirs[-1])
    environment = Environment(
        loader=FileSystemLoader(template_directory),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = environment.get_template("timeline_graph.html")
    viewer_payload = {
        "items": index_payload["items"],
        "events": events,
        "graph": graph_payload,
        "source_root": index_payload.get("source_root"),
        "generated_at": index_payload.get("generated_at"),
    }
    embedded_json = json.dumps(viewer_payload, ensure_ascii=False).replace("</", "<\\/")
    html = template.render(data_json=embedded_json)
    viewer_path = output / "timeline_graph.html"
    viewer_path.write_text(html, encoding="utf-8")
    return {
        "index": str(output / "index.json"),
        "graph": str(output / "graph.json"),
        "viewer": str(viewer_path),
        "thumbnails": str(output / "thumbs"),
    }

