# Security Policy

## Supported Versions

| Version | Supported |
| ------- | --------- |
| `0.1.x` | Yes       |

## Local-First Security Architecture

MemoryGraph is designed to run on your local machine:
- Source media directories are opened read-only and never modified.
- `desktop/server.py` binds to `127.0.0.1` by default so media endpoints are not exposed on your local network.
- Electron renderer processes run with `contextIsolation: true` and `nodeIntegration: false`.
- API keys stored in `.memorygraph.env` are excluded from version control via `.gitignore`.

## Reporting a Vulnerability

If you discover a security vulnerability (such as path traversal, XSS in the HTML viewer, command injection, or unintended network exposure):

1. **Do not open a public GitHub issue.**
2. Use GitHub's **Private Vulnerability Reporting** ("Security" tab -> "Report a vulnerability") on the repository, or contact the maintainer privately.
3. Include reproduction steps, affected version/file, and potential impact.

We aim to acknowledge reports within 72 hours and provide a fix or mitigation plan promptly.
