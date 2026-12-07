# Contributing to MemoryGraph

Thank you for considering contributing to **MemoryGraph**! Whether you are fixing a bug, improving the graph UI, adding metadata/OCR support, or improving documentation, your help is appreciated.

## Getting Started

1. **Fork** the repository and clone it locally:
   ```bash
   git clone https://github.com/<your-username>/memorygraph.git
   cd memorygraph
   ```
2. **Create a virtual environment** (Python 3.10+):
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # macOS / Linux:
   source .venv/bin/activate
   ```
3. **Install in editable mode with dev dependencies**:
   ```bash
   pip install -e ".[dev]"
   ```
4. **Run the test suite**:
   ```bash
   python -m unittest discover -s tests -v
   ```

## Electron Desktop Development

```bash
cd desktop
npm install
npm start
```

## Guidelines

- **Keep source media read-only**: MemoryGraph must never modify, move, or delete a user's original media files.
- **Local-first by default**: Core features (`scan`, `export`, `serve`, viewer UI) must work offline without requiring API keys or external cloud services.
- **Small, focused PRs**: Keep pull requests scoped to a single feature or bug fix.
- **Tests required**: Add or update unit tests in `tests/` for any bug fix or new feature.
- **No secrets or personal media**: Never commit `.memorygraph.env`, API keys, personal photos, or generated `output/` folders.

## Pull Request Process

1. Create a feature branch from `main` (e.g., `feat/heic-thumbnails` or `fix/gps-negatives`).
2. Run tests (`python -m unittest discover -s tests -v`) and linter (`ruff check memorygraph tests desktop`).
3. Open a Pull Request describing the change, motivation, and how you tested it.

## Code of Conduct

All contributors are expected to follow our [Code of Conduct](CODE_OF_CONDUCT.md).
