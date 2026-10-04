# MemoryGraph — Implementation Plan

## Phase 1: Founder MVP (Completed)
Built a local-first CLI tool that scans a media folder, extracts metadata + OCR text, builds a knowledge graph, and generates a standalone interactive HTML timeline/graph/map viewer.

- **Status:** Completed.
- **Features:** EXIF GPS mapping, HTML5 Canvas orbit/timeline routes, OCR processing pipeline, 3-hour clustering, live UI event tuning.

---

## Phase 2: Semantic AI Vision & Advanced UI (Proposed)

### Goal
Evolve MemoryGraph from a metadata viewer into an **AI-powered semantic search engine** with massive-scale UI performance, integrating external/local LLM Vision APIs and adding comprehensive temporal calendar views.

### User Review Required
> [!IMPORTANT]
> **API Management Strategy:** We will introduce a backend configuration layer for API keys (e.g., OpenAI, Gemini, local Ollama). Does the user want these keys stored in a local `.env` file, or managed securely within the frontend UI settings?

> [!IMPORTANT]
> **Semantic DB Engine:** To support vector embeddings for image search (e.g., "red car in snow"), we need a vector store. We will implement `lancedb` or `chromadb` locally as it requires zero setup for the user.

### Proposed Changes

#### 1. API Management & Vision Data Layer
Build the data layer and API management app to orchestrate vision models watching/analyzing the media pool.

##### [NEW] `memorygraph/ai_config.py`
- Manage LLM/Vision API keys and model selection (OpenAI, Gemini, Local).
- Provide a unified interface for the analysis scripts to authenticate.

##### [NEW] `memorygraph/vision_pipeline.py`
- **Semantic Embeddings:** Generate CLIP embeddings for images to allow natural language search.
- **Deep Video Analysis:** Extract frames every $N$ seconds, pass to Vision API for summarization, and store temporal tags in the graph.
- **Facial Recognition (Local):** Use `face_recognition` to detect, crop, and cluster faces, creating `Person` nodes in the graph.

#### 2. UI: Calendar Content View
Add a Google Calendar-style temporal layout.

##### [MODIFY] `templates/timeline_graph.html`
- **New Tab:** `📅 Calendar View`.
- **CSS Grid Layout:** Render month-by-month grid mapping.
- **Event Chips:** Overlay clustered events onto specific days (e.g., "Paris Trip" spans across 3 days).
- **Interactivity:** Clicking an event on the calendar immediately jumps to that event in the Timeline stream or opens it in the media gallery.

#### 3. UI/UX: Massive-Scale Timeline Virtualization
Optimize the timeline stream to handle 10,000+ items smoothly.

##### [MODIFY] `templates/timeline_graph.html`
- **Intersection Observer Virtualization:** Only render DOM nodes for media cards currently in the viewport to maintain 60 FPS scrolling regardless of library size.
- **Sticky Headers:** Keep Year/Month headers sticky at the top while scrolling down the timeline.
- **Lazy Loading:** Ensure thumbnails are truly lazy-loaded into memory only when visible.

#### 4. Semantic Search Engine
Upgrade the search bar to understand concepts, not just exact keywords.

##### [NEW] `memorygraph/search.py`
- Integration with local Vector DB.
- Endpoint/CLI command to take a text query, embed it, and return the nearest media node IDs.

##### [MODIFY] `templates/timeline_graph.html`
- **Search UI:** Upgrade the global search to hit a lightweight local search server (if running) or use pre-calculated clusters for "Smart Categories".

---

## Verification Plan

### Automated Tests
- Unit tests for the new `ai_config.py` and `vision_pipeline.py` to ensure API calls are structured correctly and fail gracefully without keys.
- Integration tests simulating a mock vector database query.

### Manual Verification
1. **API Settings:** Verify the user can input an API key in the Management UI and the backend successfully saves and authenticates it.
2. **Calendar View:** Ensure navigating months works intuitively and events render on the correct days.
3. **Timeline Performance:** Load a library of >5,000 synthetic media items and verify the timeline scrolls smoothly without DOM locking.
4. **Semantic Search:** Search for "ocean" and verify images containing water are returned even if the filename/OCR lacks the word "ocean".
