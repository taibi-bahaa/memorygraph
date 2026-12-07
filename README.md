# 🪐 MemoryGraph — Local-First Visual Knowledge & Media OS

[![License: MIT](https://img.shields.io/badge/License-MIT-38bdf8.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-34d399.svg)](https://www.python.org/downloads/)
[![Electron Desktop](https://img.shields.io/badge/Desktop-Electron%2033-a78bfa.svg)](desktop/package.json)
[![Local-First](https://img.shields.io/badge/Privacy-100%25%20Local--First-fbbf24.svg)](#privacy--security)

**MemoryGraph** turns massive, unstructured folders of photos, screenshots, and videos into an interactive, searchable **chronological timeline, world map, and visual knowledge graph** — completely offline on your machine, with zero cloud lock-in.

> Never lose track of a trip photo, a code snippet screenshot, a receipt, or a spoken clip buried in a 100 GB archive.

---

## ✨ Key Features

- **📅 Chronological Timeline & Calendar Views** — Automatic time-gap event clustering, infinite-scroll timeline stream with sticky Year/Month headers, and a Google Calendar-style monthly view.
- **🪐 60 FPS Interactive Knowledge Graph** — Explore connected **Years, Months, Days, Events, Places, Topics, and Media** across three switchable HTML5 Canvas layouts (*Concentric Orbits*, *Timeline Route*, and *Constellations*).
- **🗺️ Interactive World Map** — GPS-tagged photos plotted on dark CartoDB tiles with smooth *Fly to Location* navigation.
- **📝 Smart Classification & Screenshot OCR** — Automatically separates camera photos, screenshots, and videos, then extracts searchable text from screenshots using **Tesseract** or **EasyOCR**.
- **🤖 Optional Multimodal AI & Semantic Search** — Enrich photos and videos locally with **Ollama (LLaVA)**, cloud vision providers (**OpenAI**, **Gemini**, **Anthropic**), or the included **1-click Google Colab Gemini Multimodal Notebook** (keyframes + audio transcription).
- **🖥️ Standalone Electron Desktop App + Static HTML Export** — Browse your archive as a single self-contained `timeline_graph.html` file or via the native Electron app (`desktop/`).
- **🎬 Content Staging Exports** — Query your library and copy matching original high-resolution clips/photos straight into staging bins for Premiere, DaVinci Resolve, or CapCut.

---

## 🚀 Quick Start

### Prerequisites
- **Python 3.10+**
- Optional: **FFmpeg / FFprobe** on your `PATH` (for video thumbnails, keyframes, and audio extraction)
- Optional: **Node.js 18+** (for the Electron desktop app)

### 1. Install
```bash
git clone https://github.com/taibi-bahaa/memorygraph.git
cd memorygraph

# Editable install (exposes the `memorygraph` CLI command)
pip install -e .
```

Optional feature extras:
```bash
pip install -e ".[ocr]"     # Tesseract / EasyOCR screenshot text extraction
pip install -e ".[heif]"    # Apple HEIC / HEIF support
pip install -e ".[ai]"      # OpenAI / Gemini / Anthropic / Ollama clients
pip install -e ".[search]"  # LanceDB vector database
pip install -e ".[all]"     # Everything
```

### 2. Scan a Media Folder
MemoryGraph is **strictly read-only on your source media** — it never modifies, renames, or deletes your original files.

```bash
memorygraph scan "/path/to/your/media" --output "./output" --open
```

This generates inside `./output`:
- `timeline_graph.html` — self-contained interactive visual OS viewer
- `index.json` — structured media metadata, OCR text, EXIF, and timestamps
- `graph.json` — typed nodes & edges with community detection
- `thumbs/` — fast JPEG thumbnails for smooth scrolling

### 3. Launch the Desktop App (Optional)
```bash
cd desktop
npm install
npm start
```

Or run the local HTTP REST & UI server directly:
```bash
memorygraph serve ./output --port 9876
```

---

## ☁️ Multimodal AI Pipeline (Local or Free Google Colab)

### Option A: Local / API Vision Analysis
Copy `.memorygraph.env.example` to `.memorygraph.env` (never committed to git) and configure **Ollama** (100% offline) or your preferred API key:

```bash
cp .memorygraph.env.example .memorygraph.env
memorygraph analyze ./output/index.json --provider ollama --build-index
memorygraph search ./output/index.json "sunset over mountains" --top-k 10
```

### Option B: Lightweight Colab Bundle (Photos + Video Keyframes + Speech Audio)
Process thousands of photos and videos without uploading raw gigabytes of media:

```bash
# 1. Build a compact zip containing thumbnails, video keyframes, and 16kHz speech MP3s
memorygraph bundle ./output

# 2. Upload output/colab_bundle.zip to notebooks/memorygraph_ai_indexer.ipynb in Google Colab
#    and download enriched_metadata.json

# 3. Merge AI descriptions, objects, scenes, and transcripts back locally
memorygraph apply-ai ./enriched_metadata.json --index ./output/index.json

# 4. Re-export the HTML viewer with all AI metadata searchable
memorygraph export ./output/index.json --open
```

---

## 🧰 CLI Reference

| Command | Description |
| :--- | :--- |
| `memorygraph scan <folder> --output ./output --open` | Scan media recursively, extract EXIF/GPS/OCR, cluster events, and build the viewer |
| `memorygraph export ./output/index.json --event-gap-hours 4` | Rebuild graph & viewer from an existing `index.json` |
| `memorygraph analyze ./output/index.json --provider auto --build-index` | Run AI vision analysis and build the semantic vector index |
| `memorygraph search ./output/index.json "<query>" --top-k 10` | Search indexed media semantically |
| `memorygraph bundle ./output` | Build `colab_bundle.zip` (thumbnails, keyframes, audio, manifest) |
| `memorygraph apply-ai enriched_metadata.json --index ./output/index.json` | Merge Colab AI enrichments into your local index |
| `memorygraph export-collection ./output/index.json --query "tokyo" --dest ./staging` | Copy matching original files into a production staging folder |
| `memorygraph serve ./output --port 9876` | Start the local-only HTTP viewer & REST API server |

---

## 🏗️ Project Architecture

```text
memorygraph/
├── cli.py              # CLI commands (scan, export, analyze, search, bundle, apply-ai, serve)
├── scanner.py          # Recursive media discovery & fast SHA-256 content hashing
├── metadata.py         # EXIF date/camera/GPS extraction with provenance tracking
├── classifier.py       # Explainable photo vs. screenshot vs. video classifier
├── ocr.py              # Tesseract / EasyOCR screenshot text & topic extraction
├── video.py            # FFprobe metadata, poster thumbnails, and keyframe sampling
├── audio.py            # FFmpeg 16kHz mono speech extraction for video transcription
├── timeline.py         # Deterministic time-gap episodic event clustering
├── graph.py            # NetworkX knowledge graph & modularity community detection
├── exporter.py         # Thumbnail builder & standalone Jinja2 HTML viewer exporter
├── db.py               # SQLite persistent cache & analysis job queue
├── worker.py           # Throttled pause/resume background analysis worker
├── ai_config.py        # Multi-provider AI config (Ollama, OpenAI, Gemini, Anthropic)
├── vision_pipeline.py  # Vision analysis & deterministic local fallback embeddings
├── search.py           # LanceDB + pure-Python cosine similarity vector search
└── bundler.py          # Multi-threaded Colab bundle zip builder & enrichment merger
desktop/
├── main.js             # Electron main process & native OS menus/dialogs
├── preload.js          # Sandboxed contextBridge IPC API
└── server.py           # Localhost-only HTTP server & REST API
templates/
└── timeline_graph.html # Dark-mode interactive visual OS frontend
notebooks/
└── memorygraph_ai_indexer.ipynb  # Gemini multimodal Colab enrichment notebook
tests/                  # Unit & integration tests
```

---

## 🔒 Privacy & Security

- **100% Local-First**: Your photos, videos, SQLite databases, and thumbnails stay on your machine.
- **Non-Destructive Scanning**: Source media folders are only read — never modified or deleted.
- **Localhost-Only API**: `desktop/server.py` binds exclusively to `127.0.0.1` by default and validates thumbnail paths against directory traversal.
- **Opt-In Cloud AI**: External API calls only happen if you explicitly configure a cloud provider or run the Colab notebook.

See [SECURITY.md](SECURITY.md) for responsible disclosure guidelines.

---

## 🧪 Running Tests

```bash
python -m unittest discover -s tests -v
```

---

## 🤝 Contributing

Contributions, bug reports, and feature ideas are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) and our [Code of Conduct](CODE_OF_CONDUCT.md) before opening a pull request.

---

## 📄 License

Released under the [MIT License](LICENSE).
