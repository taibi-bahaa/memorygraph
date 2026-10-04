from __future__ import annotations

import argparse
import http.server
import json
import os
import shutil
import sys
import urllib.parse
from pathlib import Path
from typing import Any

class MemoryGraphRequestHandler(http.server.BaseHTTPRequestHandler):
    def end_headers(self) -> None:
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        super().end_headers()

    def do_OPTIONS(self) -> None:
        self.send_response(200)
        self.end_headers()

    def _send_json(self, data: Any, status: int = 200) -> None:
        body = json.dumps(data).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict[str, Any]:
        content_length = int(self.headers.get('Content-Length', 0))
        if content_length == 0:
            return {}
        body = self.rfile.read(content_length)
        try:
            return json.loads(body.decode('utf-8'))
        except json.JSONDecodeError:
            return {}

    def get_output_dir(self) -> Path:
        return Path(os.environ.get("MEMORYGRAPH_OUTPUT_DIR", "output")).resolve()

    def get_index_data(self) -> dict[str, Any]:
        index_path = self.get_output_dir() / "index.json"
        if not index_path.exists():
            return {}
        try:
            with open(index_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def serve_file(self, file_path: Path, content_type: str) -> None:
        if not file_path.exists():
            self.send_error(404, "File not found")
            return
        
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(file_path.stat().st_size))
        self.end_headers()
        
        with open(file_path, "rb") as f:
            shutil.copyfileobj(f, self.wfile)

    def do_GET(self) -> None:
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path
        query_params = urllib.parse.parse_qs(parsed_url.query)

        output_dir = self.get_output_dir()

        if path == "/":
            self.serve_file(output_dir / "timeline_graph.html", "text/html")
            
        elif path == "/api/status":
            index_data = self.get_index_data()
            stats = index_data.get("statistics", {})
            self._send_json({
                "status": "running", 
                "library_stats": stats, 
                "queue_stats": {}
            })
            
        elif path == "/api/media":
            index_data = self.get_index_data()
            self._send_json(index_data.get("items", []))
            
        elif path.startswith("/api/media/"):
            media_id = path.split("/")[-1]
            index_data = self.get_index_data()
            for item in index_data.get("items", []):
                if item.get("id") == media_id:
                    self._send_json(item)
                    return
            self._send_json({"error": "Not found"}, 404)
            
        elif path == "/api/search":
            q = query_params.get("q", [""])[0].lower()
            top_k = int(query_params.get("top_k", ["10"])[0])
            
            index_data = self.get_index_data()
            items = index_data.get("items", [])
            results = []
            
            for item in items:
                # simple keyword search
                text_corpus = []
                if "filename" in item: text_corpus.append(str(item["filename"]))
                if "path" in item: text_corpus.append(str(Path(item["path"]).name))
                if "ocr_text" in item: text_corpus.append(str(item["ocr_text"]))
                if "ai_description" in item: text_corpus.append(str(item["ai_description"]))
                if "topics" in item and isinstance(item["topics"], list):
                    text_corpus.extend(str(t) for t in item["topics"])
                    
                full_text = " ".join(text_corpus).lower()
                if q in full_text:
                    results.append(item)
                    
            self._send_json(results[:top_k])
            
        elif path == "/api/events":
            index_data = self.get_index_data()
            self._send_json(index_data.get("events", []))
            
        elif path.startswith("/thumbs/"):
            filename = path.split("/")[-1]
            self.serve_file(output_dir / "thumbs" / filename, "image/jpeg")
            
        else:
            self.send_error(404, "Not found")

    def do_POST(self) -> None:
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path

        if path == "/api/scan":
            body = self._read_json_body()
            source = body.get("source")
            if not source:
                self._send_json({"error": "source required"}, 400)
                return
            
            # Since this is a lightweight server without external deps or async, we can just call CLI or subprocess
            # Or run synchronously (for this MVP server)
            try:
                import subprocess
                # Run the scan command
                subprocess.Popen([
                    sys.executable, "-m", "memorygraph", "scan", source, 
                    "--output", str(self.get_output_dir())
                ])
                self._send_json({"status": "scan_started", "source": source})
            except Exception as e:
                self._send_json({"error": str(e)}, 500)
                
        elif path == "/api/export-collection":
            body = self._read_json_body()
            query = body.get("query", "").lower()
            dest_str = body.get("destination")
            
            if not dest_str:
                self._send_json({"error": "destination required"}, 400)
                return
                
            dest = Path(dest_str)
            dest.mkdir(parents=True, exist_ok=True)
            
            index_data = self.get_index_data()
            items = index_data.get("items", [])
            copied = 0
            
            for item in items:
                text_corpus = []
                if "filename" in item: text_corpus.append(str(item["filename"]))
                if "path" in item: text_corpus.append(str(Path(item["path"]).name))
                if "ocr_text" in item: text_corpus.append(str(item["ocr_text"]))
                if "ai_description" in item: text_corpus.append(str(item["ai_description"]))
                if "topics" in item and isinstance(item["topics"], list):
                    text_corpus.extend(str(t) for t in item["topics"])
                if "timestamp" in item: text_corpus.append(str(item["timestamp"]))
                
                full_text = " ".join(text_corpus).lower()
                if query in full_text:
                    src_path = Path(item["path"])
                    if src_path.exists():
                        try:
                            shutil.copy2(src_path, dest / src_path.name)
                            copied += 1
                        except Exception:
                            pass
                            
            self._send_json({"status": "exported", "copied": copied, "destination": str(dest)})
            
        else:
            self.send_error(404, "Not found")

class MemoryGraphServer(http.server.HTTPServer):
    pass

def main(port: int = 9876, output_dir: str | None = None) -> int:
    if output_dir:
        os.environ["MEMORYGRAPH_OUTPUT_DIR"] = str(Path(output_dir).expanduser().resolve())
        
    server_address = ("", port)
    httpd = MemoryGraphServer(server_address, MemoryGraphRequestHandler)
    print(f"Starting lightweight MemoryGraph server on port {port}...")
    print(f"Serving output from: {os.environ.get('MEMORYGRAPH_OUTPUT_DIR', 'output')}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server.")
    finally:
        httpd.server_close()
    return 0

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=9876)
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--project-root", default=".")
    args = parser.parse_args()
    os.environ["MEMORYGRAPH_PROJECT_ROOT"] = str(Path(args.project_root).expanduser().resolve())
    sys.exit(main(args.port, args.output_dir))

