# MemoryGraph — Visual Knowledge & Media OS

MemoryGraph is a local-first visual knowledge graph, chronological timeline, and semantic media operating system. It transforms massive folders of mixed photos, screenshots, and videos into an interactive knowledge base with zero cloud lock-in.

---

## 🚀 Quick Start

### 1. Python CLI Pipeline
```powershell
# Install dependencies
python -m pip install -r requirements.txt

# Scan your media folder and generate the interactive viewer
python -m memorygraph scan "D:\Your\Media" --output ".\output" --open
```

### 2. Standalone Desktop App (Electron)
```powershell
# Launch the native desktop application
cd desktop
npm install
npm start
```

---

## 🌟 Core Features

### 🖥️ Native Visual OS Interface
- 🗓️ **Google Calendar View**: Monthly grid with color-coded event chips, date navigation, and day-inspection popups.
- 📅 **Virtualized Timeline Stream**: Infinite-scroll feed with sticky Year & Month headers and IntersectionObserver lazy loading.
- 🪐 **Structured Knowledge Graph**: 60 FPS HTML5 Canvas engine with 3 switchable layouts:
  - *Concentric Orbits*: Solar system view with Year rings and Media satellites.
  - *Timeline Route*: Transit line organizing episodic stations chronologically.
  - *Constellations*: Clustered community galaxies.
- 🗺️ **Interactive World Map**: GPS-tagged photo pins on dark CartoDB tiles with "Fly to Location" animations.
- 🖼️ **Dense Media Gallery**: Fast filtering by Photos, Screenshots, Videos, and Geotagged media.
- 💡 **Deep Lightbox & OCR Copier**: EXIF reader, video player, and one-click OCR text clipboard copier.
- ⚙️ **Control Center**: Dynamic event gap clustering slider, graph tuning, and database export.

---

## 🤖 AI Vision, Semantic Search & Agent Automation

MemoryGraph supports local offline AI models (via **Ollama**) as well as cloud vision providers (OpenAI, Gemini, Anthropic).

### Semantic Vector Search
Search your library conceptually (e.g. *"sunset over the ocean"*, *"receipt from restaurant"*, *"night shot with neon"*):
```powershell
python -m memorygraph search .\output\index.json "sunset over mountains" --top-k 10
```

### Batch AI Vision Analysis
Enrich media with AI descriptions, detected objects, scenes, and mood tags:
```powershell
# Local Free Offline AI (Ollama / LLaVA):
python -m memorygraph analyze .\output\index.json --provider ollama

# Cloud API Vision:
python -m memorygraph analyze .\output\index.json --provider openai
```

### Content Creation & Export Bins (Agent API)
Automatically find matching footage and copy high-res originals into staging folders for video editing (Premiere, CapCut, DaVinci):
```powershell
python -m memorygraph export-collection .\output\index.json --query "tokyo night" --dest "C:\Videos\Staging"
```

### Local API Server
Start the local HTTP REST backend serving the UI and API endpoints:
```powershell
python -m memorygraph serve .\output --port 9876
```

---

## 📦 Architecture & Database

- **SQLite Persistent DB** (`memorygraph.db`): Incremental caching and hash-based diffing for 100GB+ libraries.
- **Background Worker Queue** (`worker.py`): Throttles frame extraction and local AI inference without freezing your machine.
- **Vector Index** (`lancedb` + pure Python cosine similarity fallback).
- **100% Offline & Private**: All data, thumbnails, and embeddings remain strictly on your local device.

---

## 🧪 Testing

Run all unit and integration tests:
```powershell
python -m unittest discover tests -v
```
