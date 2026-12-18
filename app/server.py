#!/usr/bin/env python3
"""
Local HTTP Server & Live Routing API for Bangkok Sidewalk Accessibility Dashboard.

Serves the standalone dashboard (`app/bangkok_accessibility_dashboard.html`),
lazy-loaded vector layers (`app/data/walkable_footways.js`), and interactive
REST endpoints:
  - GET /api/health
  - GET /api/districts?q=<search>&quadrant=<quadrant>
  - GET /api/route?orig=<lat>,<lon>&dest=<lat>,<lon>
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import sys
import threading
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, urlparse

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
APP_DIR = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("DashboardServer")

_GRAPH_LOCK = threading.Lock()
_BANGKOK_GRAPH: Optional[Any] = None
_BANGKOK_WC_GRAPH: Optional[Any] = None

# Strict Bangkok bounding box for /api/route coordinate sanity checks
_BKK_LAT_MIN, _BKK_LAT_MAX = 13.3, 14.2
_BKK_LON_MIN, _BKK_LON_MAX = 100.1, 101.1

# Only these static assets are served publicly from app/
_ALLOWED_STATIC_PATHS = {
    "/": "bangkok_accessibility_dashboard.html",
    "/index.html": "bangkok_accessibility_dashboard.html",
    "/bangkok_accessibility_dashboard.html": "bangkok_accessibility_dashboard.html",
    "/data/walkable_footways.js": "data/walkable_footways.js",
}


def _get_bangkok_graphs() -> Tuple[Any, Any]:
    """Lazy-load and cache the citywide Bangkok walkable and wheelchair NetworkX graphs."""
    global _BANGKOK_GRAPH, _BANGKOK_WC_GRAPH
    if _BANGKOK_GRAPH is not None and _BANGKOK_WC_GRAPH is not None:
        return _BANGKOK_GRAPH, _BANGKOK_WC_GRAPH

    with _GRAPH_LOCK:
        if _BANGKOK_GRAPH is not None and _BANGKOK_WC_GRAPH is not None:
            return _BANGKOK_GRAPH, _BANGKOK_WC_GRAPH
        from src.geospatial.load import load_bangkok_layers
        from src.network.build_graph import build_pedestrian_graph, build_wheelchair_subgraph

        proc_dir = PROJECT_ROOT / "data/processed/osm/bangkok"
        logger.info("Building citywide Bangkok pedestrian routing graph (first live route request)...")
        layers = load_bangkok_layers(proc_dir, to_utm=False)
        graph = build_pedestrian_graph(layers["combined_network"], snap_tolerance_m=2.5)
        wc_graph = build_wheelchair_subgraph(graph)
        _BANGKOK_GRAPH = graph
        _BANGKOK_WC_GRAPH = wc_graph
        logger.info(
            "Cached Bangkok routing graph: %d nodes, %d edges",
            _BANGKOK_GRAPH.number_of_nodes(),
            _BANGKOK_GRAPH.number_of_edges(),
        )
        return _BANGKOK_GRAPH, _BANGKOK_WC_GRAPH


class AccessibilityDashboardHandler(SimpleHTTPRequestHandler):
    """Serves allowlisted dashboard assets plus /api/districts and /api/route endpoints."""

    def end_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()

    def list_directory(self, path: str):  # type: ignore[override]
        self.send_error(404, "Not found")
        return None

    def send_head(self):  # type: ignore[override]
        parsed = urlparse(self.path)
        if "\x00" in parsed.path:
            self.send_error(404, "Not found")
            return None
        rel_asset = _ALLOWED_STATIC_PATHS.get(parsed.path)
        if rel_asset is None:
            self.send_error(404, "Not found")
            return None
        resolved = (APP_DIR / rel_asset).resolve()
        if not resolved.is_relative_to(APP_DIR.resolve()) or not resolved.is_file():
            self.send_error(404, "Not found")
            return None
        self.path = "/" + rel_asset
        return super().send_head()

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/health":
            self._send_json(200, {"status": "ok", "graph_cached": _BANGKOK_GRAPH is not None})
            return

        if path == "/api/districts":
            results_csv = PROJECT_ROOT / "experiments/results.csv"
            if not results_csv.exists():
                self._send_json(404, {"error": "experiments/results.csv not found. Run pipeline first."})
                return
            try:
                df = pd.read_csv(results_csv)
                qs = parse_qs(parsed.query)
                q_str = qs.get("q", [""])[0].strip().lower()[:100]
                quad_str = qs.get("quadrant", [""])[0].strip()[:80]

                if q_str:
                    mask = (
                        df["district_name_en"].astype(str).str.lower().str.contains(q_str, regex=False, na=False)
                        | df["name"].astype(str).str.lower().str.contains(q_str, regex=False, na=False)
                    )
                    df = df[mask]
                if quad_str and "district_quadrant" in df.columns:
                    df = df[df["district_quadrant"].astype(str) == quad_str]

                clean_df = df.astype(object).where(pd.notna(df), None)
                clean_records = clean_df.to_dict(orient="records")
                self._send_json(200, {"districts_count": len(clean_records), "districts": clean_records})
            except Exception:
                logger.exception("District query failed")
                self._send_json(500, {"error": "Internal district query error."})
            return

        if path == "/api/route":
            qs = parse_qs(parsed.query)
            try:
                o_parts = [float(x.strip()) for x in qs.get("orig", [""])[0].split(",")]
                d_parts = [float(x.strip()) for x in qs.get("dest", [""])[0].split(",")]
                if len(o_parts) != 2 or len(d_parts) != 2:
                    raise ValueError("orig and dest must be 'lat,lon' pairs.")
                if not all(math.isfinite(v) for v in (*o_parts, *d_parts)):
                    raise ValueError("Coordinates must be finite numbers.")
                for lat, lon in ((o_parts[0], o_parts[1]), (d_parts[0], d_parts[1])):
                    if not (_BKK_LAT_MIN <= lat <= _BKK_LAT_MAX and _BKK_LON_MIN <= lon <= _BKK_LON_MAX):
                        raise ValueError("Coordinates must lie within the Bangkok service area.")
            except ValueError as exc:
                self._send_json(400, {"error": f"Invalid coordinates: {exc}"})
                return

            try:
                from src.network.routing import compute_accessible_route

                G, G_wc = _get_bangkok_graphs()
                res = compute_accessible_route(
                    G,
                    (o_parts[0], o_parts[1]),
                    (d_parts[0], d_parts[1]),
                    G_wc=G_wc,
                )
                res["mode"] = "live_networkx_bangkok"
                self._send_json(200, res)
            except FileNotFoundError:
                self._send_json(
                    503,
                    {"error": "Bangkok processed network GeoJSON not found. Run scripts/run_bangkok_pipeline.py first."},
                )
            except Exception:
                logger.exception("Live route computation failed")
                self._send_json(500, {"error": "Internal routing error."})
            return

        return super().do_GET()


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve Bangkok Sidewalk Accessibility Interactive Dashboard.")
    parser.add_argument("--port", type=int, default=8080, help="Port to serve HTTP dashboard on.")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host interface to bind.")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open browser window.")
    args = parser.parse_args()

    handler = partial(AccessibilityDashboardHandler, directory=str(APP_DIR))
    server = ThreadingHTTPServer((args.host, args.port), handler)
    url = f"http://{args.host}:{args.port}/"
    logger.info("Serving Bangkok Sidewalk Accessibility Dashboard at %s", url)
    logger.info("REST API active: /api/health, /api/districts, /api/route?orig=lat,lon&dest=lat,lon")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down dashboard server.")
        server.server_close()


if __name__ == "__main__":
    main()
