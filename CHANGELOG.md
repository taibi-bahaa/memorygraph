# Changelog

All notable changes to **MemoryGraph** will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-07

### Added
- **Core Media Pipeline**: Recursive scanner, SHA-256 hashing with large-file fast sampling, EXIF/GPS/camera metadata extraction, and explainable photo/screenshot/video classification.
- **OCR & Video/Audio Processing**: Tesseract/EasyOCR screenshot text extraction, FFprobe video metadata, thumbnail & keyframe extraction, and 16kHz mono speech extraction.
- **Knowledge Graph & Timeline**: Deterministic time-gap event clustering, NetworkX typed graph generation with modularity communities, and standalone dark-mode HTML5 viewer (`Timeline`, `Calendar`, `Structured Graph`, `World Map`, `Gallery`, `Settings`).
- **Local Persistence & Desktop App**: SQLite database cache (`MemoryGraphDB`), throttled background analysis worker, localhost HTTP API server (`desktop/server.py`), and Electron desktop wrapper (`desktop/main.js`).
- **Multimodal AI & Colab Pipeline**: `bundle` and `apply-ai` CLI commands, Google Colab Gemini multimodal notebook, multi-provider vision pipeline (`ollama`, `openai`, `gemini`, `anthropic`), and LanceDB + local fallback semantic search.
- **Open-Source Packaging**: MIT License, PEP 621 `pyproject.toml`, community docs, GitHub Actions CI, and issue/PR templates.
