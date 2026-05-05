"""Local dashboard server for Cloud Thrift."""

from __future__ import annotations

import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from lambda_function import LocalContext, run_cloud_thrift
from monitor import (
    collect_ec2_metrics,
    get_cost_data,
    list_ec2_instances,
    list_lambda_functions,
    list_rds_instances,
    list_unattached_ebs_volumes,
    load_demo_inventory,
)
from policy_engine import build_utilization_summary, load_policy
from report_generator import aggregate_service_costs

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
        elif parsed.path == "/api/snapshot":
            self._serve_snapshot()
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

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._cors_headers()
        self.end_headers()

    def _cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Access-Control-Max-Age", "86400")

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

    def _serve_snapshot(self) -> None:
        """Return the current inventory + utilization without executing actions."""
        try:
            policy = load_policy("config.json")
            region = policy.get("region", "ap-south-1")
            source = "demo"
            instances = list_ec2_instances(region, source)
            ebs_volumes = list_unattached_ebs_volumes(region, source)
            rds_instances = list_rds_instances(region, source)
            lambda_functions = list_lambda_functions(region, source)
            metrics = collect_ec2_metrics(
                instances, int(policy.get("lookback_days", 7)), region, source
            )
            cost_data = get_cost_data(days=28, source=source)
            utilization_summary = build_utilization_summary(
                instances, metrics, ebs_volumes, rds_instances, lambda_functions, policy
            )
            service_costs = aggregate_service_costs(cost_data)
            inventory = load_demo_inventory()
            self._send_json(
                {
                    "account_id": inventory.get("account_id", "unknown"),
                    "region": region,
                    "instances": instances,
                    "ec2_metrics": metrics,
                    "ebs_volumes": ebs_volumes,
                    "rds_instances": rds_instances,
                    "lambda_functions": lambda_functions,
                    "utilization_summary": utilization_summary,
                    "service_costs": service_costs,
                    "policy": {
                        "idle_cpu_threshold": policy.get("idle_cpu_threshold"),
                        "rds_cpu_threshold": policy.get("rds_cpu_threshold"),
                        "lookback_days": policy.get("lookback_days"),
                        "resource_types": policy.get("resource_types"),
                    },
                }
            )
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=500)

    def _send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self._cors_headers()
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
