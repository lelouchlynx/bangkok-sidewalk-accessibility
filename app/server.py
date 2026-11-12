#!/usr/bin/env python3
"""
Local Analytics Web Server for Bangkok Sidewalk Accessibility Intelligence.

Serves the interactive 50-district dashboard (`app/bangkok_accessibility_dashboard.html`)
and exposes JSON API endpoints (`/api/districts`, `/api/summary`, `/api/error-audit`).

Usage:
    python app/server.py [--port 8080]
"""

from __future__ import annotations

import argparse
import json
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import sys
from urllib.parse import urlparse

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


class AccessibilityDashboardHandler(SimpleHTTPRequestHandler):
    """HTTP handler serving the dashboard HTML and JSON analytics endpoints."""

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html", "/dashboard"):
            dashboard_file = PROJECT_ROOT / "app/bangkok_accessibility_dashboard.html"
            if dashboard_file.exists():
                content = dashboard_file.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                return

        if parsed.path == "/api/summary":
            summary_file = PROJECT_ROOT / "experiments/bangkok_evaluation_summary.json"
            payload = json.loads(summary_file.read_text(encoding="utf-8")) if summary_file.exists() else {}
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/api/error-audit":
            audit_file = PROJECT_ROOT / "experiments/bangkok_error_audit.json"
            payload = json.loads(audit_file.read_text(encoding="utf-8")) if audit_file.exists() else {}
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)
            return

        return super().do_GET()


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve Bangkok Sidewalk Accessibility Dashboard.")
    parser.add_argument("--port", type=int, default=8080, help="Port to serve HTTP dashboard on.")
    args = parser.parse_args()

    server = HTTPServer(("127.0.0.1", args.port), AccessibilityDashboardHandler)
    print(f"Serving Bangkok Sidewalk Accessibility Platform at http://127.0.0.1:{args.port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
