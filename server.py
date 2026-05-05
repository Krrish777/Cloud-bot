"""Local dashboard server for Cloud Thrift."""

from __future__ import annotations

import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from lambda_function import LocalContext, run_cloud_thrift

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
REPORTS_DIR = BASE_DIR / "reports"
LATEST_RESULT: dict[str, Any] | None = None


class CloudThriftHandler(BaseHTTPRequestHandler):
    server_version = "CloudThriftLocal/1.0"

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._serve_file(STATIC_DIR / "index.html")
        elif parsed.path == "/api/latest":
            self._send_json(LATEST_RESULT or {"message": "No run has been executed yet."})
        elif parsed.path == "/api/run":
            query = parse_qs(parsed.query)
            payload = {
                "mode": query.get("mode", ["dry-run"])[0],
                "source": "demo",
                "policy_overrides": {
                    "idle_cpu_threshold": float(query.get("threshold", [5.0])[0]),
                    "lookback_days": int(query.get("lookback_days", [7])[0]),
                },
            }
            self._execute_run(payload)
        elif parsed.path.startswith("/static/"):
            self._serve_file(STATIC_DIR / parsed.path.removeprefix("/static/"))
        elif parsed.path.startswith("/reports/"):
            self._serve_file(REPORTS_DIR / parsed.path.removeprefix("/reports/"))
        else:
            self.send_error(404, "Not found")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/run":
            self.send_error(404, "Not found")
            return

        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8") if length else "{}"
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            self.send_error(400, "Invalid JSON")
            return
        self._execute_run(payload)

    def log_message(self, fmt: str, *args: Any) -> None:
        print("[CloudThrift]", fmt % args)

    def _execute_run(self, payload: dict[str, Any]) -> None:
        global LATEST_RESULT
        try:
            LATEST_RESULT = run_cloud_thrift(payload, LocalContext())
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=500)
            return
        self._send_json(LATEST_RESULT)

    def _send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _serve_file(self, path: Path) -> None:
        resolved = path.resolve()
        allowed_roots = [STATIC_DIR.resolve(), REPORTS_DIR.resolve()]
        if resolved != (STATIC_DIR / "index.html").resolve() and not any(
            resolved == root or root in resolved.parents for root in allowed_roots
        ):
            self.send_error(403, "Forbidden")
            return
        if not resolved.exists() or not resolved.is_file():
            self.send_error(404, "File not found")
            return

        content = resolved.read_bytes()
        content_type = mimetypes.guess_type(str(resolved))[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Run the Cloud Thrift dashboard server.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), CloudThriftHandler)
    print(f"Cloud Thrift dashboard running at http://{args.host}:{args.port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
