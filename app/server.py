#!/usr/bin/env python3
"""
Local HTTP Server & Advisory Path API for Bangkok Sidewalk Accessibility Explorer.

Serves the standalone Explorer (`app/bangkok_accessibility_dashboard.html`),
lazy-loaded vector layers (`app/data/walkable_footways.js`, `app/data/obstacles_summary.js`),
and interactive REST endpoints:
  - GET /api/health
  - GET /api/districts?q=<search>&quadrant=<quadrant>
  - GET /api/route?orig=<lat>,<lon>&dest=<lat>,<lon>&mode=all|wheelchair|bicycle|ambulatory&avoid_obstacles=1|0
  - GET /api/obstacles?bbox=south,west,north,east&category=<cat>&source=all|traffy|cv|osm&open_only=0|1&limit=500
  - GET /api/geocode?q=<query>&limit=10
  - GET /api/validation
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
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
APP_DIR = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("DashboardServer")

_GRAPH_LOCK = threading.Lock()
_PLACES_LOCK = threading.Lock()
_OSM_OBS_LOCK = threading.Lock()
_DISTRICTS_LOCK = threading.Lock()
_ROUTE_SEMAPHORE = threading.Semaphore(2)

_MULTIMODAL_ROUTER: Optional[Any] = None
_PLACES_INDEX: Optional[List[Dict[str, Any]]] = None
_OSM_BARRIERS_CACHE: Optional[List[Dict[str, Any]]] = None
_DISTRICTS_CACHE: Optional[Tuple[Tuple[str, int, int], pd.DataFrame]] = None

# Configurable paths (can be patched cleanly in tests)
_OBSTACLES_SQLITE_PATH: Path = PROJECT_ROOT / "data/processed/traffy/bangkok_traffy_obstacles.sqlite"
_PLACES_INDEX_PATH: Path = PROJECT_ROOT / "data/processed/network/bangkok_places_index.json.gz"
_EXPERIMENTS_DIR: Path = PROJECT_ROOT / "experiments"

# Strict Bangkok bounding box & max route distance for sanity checks
_BKK_LAT_MIN, _BKK_LAT_MAX = 13.3, 14.2
_BKK_LON_MIN, _BKK_LON_MAX = 100.1, 101.1
_MAX_ROUTE_DISTANCE_KM = 60.0
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})

_VALID_ROUTE_MODES = frozenset({"all", "wheelchair", "bicycle", "ambulatory"})
_VALID_OBSTACLE_SOURCES = frozenset({"all", "traffy", "cv", "osm"})

# Only these static assets are served publicly from app/
_ALLOWED_STATIC_PATHS = {
    "/": "bangkok_accessibility_dashboard.html",
    "/index.html": "bangkok_accessibility_dashboard.html",
    "/bangkok_accessibility_dashboard.html": "bangkok_accessibility_dashboard.html",
    "/data/walkable_footways.js": "data/walkable_footways.js",
    "/data/obstacles_summary.js": "data/obstacles_summary.js",
}


def _get_multimodal_router() -> Any:
    """Lazy-load and cache the low-RAM multimodal router (SQLite -> NPZ -> GeoJSON)."""
    global _MULTIMODAL_ROUTER
    if _MULTIMODAL_ROUTER is not None:
        return _MULTIMODAL_ROUTER

    with _GRAPH_LOCK:
        if _MULTIMODAL_ROUTER is not None:
            return _MULTIMODAL_ROUTER
        from src.network.multimodal_router import BangkokMultimodalRouter

        logger.info("Loading Bangkok multimodal routing graph (first live route request)...")
        router = BangkokMultimodalRouter()
        _MULTIMODAL_ROUTER = router
        logger.info(
            "Cached multimodal router (%s): %d nodes, %d edges",
            router.engine,
            router.node_count,
            router.edge_count,
        )
        return _MULTIMODAL_ROUTER


def _get_places_index() -> List[Dict[str, Any]]:
    global _PLACES_INDEX
    if _PLACES_INDEX is not None:
        return _PLACES_INDEX
    with _PLACES_LOCK:
        if _PLACES_INDEX is not None:
            return _PLACES_INDEX
        from src.network.multimodal_router import load_places_index

        _PLACES_INDEX = load_places_index(_PLACES_INDEX_PATH)
        return _PLACES_INDEX


def _get_osm_barriers_cache() -> List[Dict[str, Any]]:
    """Lazily cache OSM stair and narrow (<1.50m) barrier centroids if GeoJSONs exist."""
    global _OSM_BARRIERS_CACHE
    if _OSM_BARRIERS_CACHE is not None:
        return _OSM_BARRIERS_CACHE
    with _OSM_OBS_LOCK:
        if _OSM_BARRIERS_CACHE is not None:
            return _OSM_BARRIERS_CACHE
        items: List[Dict[str, Any]] = []
        proc_bkk = PROJECT_ROOT / "data/processed/osm/bangkok"
        stairs_path = proc_bkk / "bangkok_stairs.geojson"
        if stairs_path.is_file():
            try:
                import geopandas as gpd

                gdf_s = gpd.read_file(stairs_path).to_crs("EPSG:4326")
                for _, row in gdf_s.iterrows():
                    geom = row.geometry
                    if geom is None or geom.is_empty:
                        continue
                    has_wc_ramp = str(row.get("ramp", "")).lower() == "yes" and str(row.get("wheelchair", "")).lower() == "yes"
                    if has_wc_ramp:
                        continue
                    c = geom.centroid
                    items.append({
                        "id": f"osm_stair_{row.get('feature_id', len(items))}",
                        "source": "osm",
                        "category": "unramped_stairs",
                        "district_name_en": str(row.get("district_name_en") or ""),
                        "state": "mapped_barrier",
                        "timestamp": "",
                        "description": str(row.get("name") or "Un-ramped pedestrian stairway"),
                        "photo_url": "",
                        "lat": round(float(c.y), 6),
                        "lon": round(float(c.x), 6),
                        "severity": 0.9,
                        "is_open": True,
                    })
            except Exception as exc:
                logger.warning("Failed to load OSM stairs fallback: %s", exc)

        fw_path = proc_bkk / "bangkok_footways.geojson"
        if fw_path.is_file():
            try:
                import geopandas as gpd

                gdf_fw = gpd.read_file(fw_path).to_crs("EPSG:4326")
                if "width_m" in gdf_fw.columns:
                    narrow = gdf_fw[pd.to_numeric(gdf_fw["width_m"], errors="coerce") < 1.50]
                    for _, row in narrow.iterrows():
                        geom = row.geometry
                        if geom is None or geom.is_empty:
                            continue
                        c = geom.centroid
                        wm = float(row["width_m"])
                        items.append({
                            "id": f"osm_narrow_{row.get('feature_id', len(items))}",
                            "source": "osm",
                            "category": "narrow_width",
                            "district_name_en": str(row.get("district_name_en") or ""),
                            "state": "mapped_barrier",
                            "timestamp": "",
                            "description": f"{row.get('name') or 'Narrow footpath'} ({wm:.2f} m wide < 1.50 m)",
                            "photo_url": "",
                            "lat": round(float(c.y), 6),
                            "lon": round(float(c.x), 6),
                            "severity": 0.85,
                            "is_open": True,
                        })
            except Exception as exc:
                logger.warning("Failed to load OSM narrow barriers fallback: %s", exc)

        _OSM_BARRIERS_CACHE = items
        return _OSM_BARRIERS_CACHE


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in km between two WGS84 points."""
    r_km = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2.0) ** 2
    return 2.0 * r_km * math.asin(min(1.0, math.sqrt(a)))


def _extract_host_without_port(host_header: str) -> str:
    """Extract normalized hostname from HTTP Host header (supporting IPv6 brackets)."""
    h = (host_header or "").strip().lower()
    if not h:
        return ""
    if h.startswith("["):
        end = h.find("]")
        if end == -1:
            return ""
        return h[1:end]
    if h.count(":") == 1:
        return h.rsplit(":", 1)[0]
    return h


def _get_districts_df_cached(results_csv: Path) -> pd.DataFrame:
    """Load experiments/results.csv with mtime+size-keyed in-memory caching."""
    global _DISTRICTS_CACHE
    stat = results_csv.stat()
    cache_key = (str(results_csv.resolve()), stat.st_mtime_ns, stat.st_size)
    with _DISTRICTS_LOCK:
        if _DISTRICTS_CACHE is not None and _DISTRICTS_CACHE[0] == cache_key:
            return _DISTRICTS_CACHE[1]
        df = pd.read_csv(results_csv)
        _DISTRICTS_CACHE = (cache_key, df)
        return df


def _read_optional_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {"data": data}
    except Exception as exc:
        logger.warning("Failed to parse JSON %s: %s", path, exc)
        return None


def _parse_bool_flag(raw: str, param_name: str) -> bool:
    val = str(raw).strip().lower()
    if val in ("1", "true", "yes"):
        return True
    if val in ("0", "false", "no"):
        return False
    raise ValueError(f"{param_name} must be 1/0 or true/false.")


class AccessibilityDashboardHandler(SimpleHTTPRequestHandler):
    """Serves allowlisted dashboard assets plus multimodal routing, obstacle, geocode & validation APIs."""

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

    def _handle_health(self) -> None:
        from src.network.multimodal_router import count_obstacles_sqlite

        obs_counts = count_obstacles_sqlite(_OBSTACLES_SQLITE_PATH)
        places_loaded = _PLACES_INDEX is not None or _PLACES_INDEX_PATH.is_file()
        self._send_json(
            200,
            {
                "status": "ok",
                "graph_cached": _MULTIMODAL_ROUTER is not None,
                "multimodal_graph_loaded": _MULTIMODAL_ROUTER is not None,
                "engine": _MULTIMODAL_ROUTER.engine if _MULTIMODAL_ROUTER is not None else None,
                "obstacles_loaded": obs_counts["total"] > 0,
                "obstacles_count": obs_counts["total"],
                "places_loaded": places_loaded,
                "modes": ["wheelchair", "bicycle", "ambulatory"],
            },
        )

    def _check_loopback_host(self) -> bool:
        """Mitigate DNS rebinding when bound to a loopback interface."""
        server_addr = getattr(self.server, "server_address", None)
        bound_host = str(server_addr[0]).strip().lower() if server_addr else ""
        if bound_host.startswith("[") and bound_host.endswith("]"):
            bound_host = bound_host[1:-1]
        if bound_host not in _LOOPBACK_HOSTS:
            return True
        host_header = self.headers.get("Host", "")
        parsed_host = _extract_host_without_port(host_header)
        if parsed_host in _LOOPBACK_HOSTS:
            return True
        self._send_json(403, {"error": "Forbidden Host header."})
        return False

    def _handle_districts(self, query: str) -> None:
        results_csv = _EXPERIMENTS_DIR / "results.csv"
        if not results_csv.exists():
            self._send_json(404, {"error": "experiments/results.csv not found. Run pipeline first."})
            return
        try:
            df = _get_districts_df_cached(results_csv)
            qs = parse_qs(query)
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

    def _handle_route(self, query: str) -> None:
        qs = parse_qs(query)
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
            if _haversine_km(o_parts[0], o_parts[1], d_parts[0], d_parts[1]) > _MAX_ROUTE_DISTANCE_KM:
                raise ValueError(f"Straight-line route distance exceeds {_MAX_ROUTE_DISTANCE_KM:.0f} km limit.")

            mode_raw = qs.get("mode", ["all"])[0].strip().lower()
            if mode_raw not in _VALID_ROUTE_MODES:
                raise ValueError("mode must be one of: all, wheelchair, bicycle, ambulatory.")

            avoid_raw = qs.get("avoid_obstacles", ["1"])[0]
            avoid_obs = _parse_bool_flag(avoid_raw, "avoid_obstacles")
        except ValueError as exc:
            self._send_json(400, {"error": f"Invalid route parameters: {exc}"})
            return

        if not _ROUTE_SEMAPHORE.acquire(timeout=0.5):
            self._send_json(429, {"error": "Routing busy, please retry"})
            return

        try:
            router = _get_multimodal_router()
            res = router.route(
                (o_parts[0], o_parts[1]),
                (d_parts[0], d_parts[1]),
                mode=mode_raw,
                avoid_obstacles=avoid_obs,
            )
            res["mode"] = mode_raw
            self._send_json(200, res)
        except FileNotFoundError:
            self._send_json(
                503,
                {"error": "Bangkok processed routing network not found. Sync graph SQLite or run scripts/run_bangkok_pipeline.py first."},
            )
        except Exception:
            logger.exception("Live route computation failed")
            self._send_json(500, {"error": "Internal routing error."})
        finally:
            _ROUTE_SEMAPHORE.release()

    def _handle_obstacles(self, query: str) -> None:
        from src.network.multimodal_router import count_obstacles_sqlite, query_obstacles_sqlite

        qs = parse_qs(query)
        try:
            bbox_raw = qs.get("bbox", [""])[0].strip()
            parts = [float(x.strip()) for x in bbox_raw.split(",")]
            if len(parts) != 4:
                raise ValueError("bbox must be 'south,west,north,east'.")
            if not all(math.isfinite(v) for v in parts):
                raise ValueError("bbox coordinates must be finite numbers.")
            south, west, north, east = parts
            if south >= north or west >= east:
                raise ValueError("bbox must satisfy south < north and west < east.")
            if south < -90 or north > 90 or west < -180 or east > 180:
                raise ValueError("bbox coordinates out of latitude/longitude range.")

            source_raw = qs.get("source", ["all"])[0].strip().lower()
            if source_raw not in _VALID_OBSTACLE_SOURCES:
                raise ValueError("source must be one of: all, traffy, cv, osm.")

            category_raw = qs.get("category", [""])[0].strip().lower()[:64]
            open_only_raw = qs.get("open_only", ["0"])[0]
            open_only = _parse_bool_flag(open_only_raw, "open_only")
            limit_raw = qs.get("limit", ["500"])[0].strip()
            limit = max(1, min(1000, int(limit_raw)))
        except ValueError as exc:
            self._send_json(400, {"error": f"Invalid obstacle query parameters: {exc}"})
            return

        try:
            results: List[Dict[str, Any]] = []
            source_counts = {"traffy": 0, "cv": 0, "osm": 0}
            has_sqlite = _OBSTACLES_SQLITE_PATH.is_file()
            sqlite_counts = count_obstacles_sqlite(_OBSTACLES_SQLITE_PATH) if has_sqlite else {"total": 0, "osm": 0}

            if has_sqlite:
                sq_rows = query_obstacles_sqlite(
                    _OBSTACLES_SQLITE_PATH,
                    south=south,
                    west=west,
                    north=north,
                    east=east,
                    category=category_raw,
                    source=source_raw,
                    limit=limit,
                    open_only=open_only,
                )
                for r in sq_rows:
                    src = str(r.get("source", "traffy")).lower()
                    if src in source_counts:
                        source_counts[src] += 1
                    results.append(r)

            remaining = max(0, limit - len(results))
            if source_raw in ("all", "osm") and remaining > 0 and sqlite_counts.get("osm", 0) == 0:
                osm_items = _get_osm_barriers_cache()
                for item in osm_items:
                    if not (south <= item["lat"] <= north and west <= item["lon"] <= east):
                        continue
                    if open_only and not item.get("is_open", True):
                        continue
                    item_cat = item["category"].lower()
                    if category_raw and category_raw != "all":
                        if category_raw in ("narrow_width", "narrow_sidewalk"):
                            if item_cat not in ("narrow_width", "narrow_sidewalk"):
                                continue
                        elif item_cat != category_raw:
                            continue
                    results.append(item)
                    source_counts["osm"] += 1
                    if len(results) >= limit:
                        break

            self._send_json(
                200,
                {
                    "count": len(results),
                    "source_counts": source_counts,
                    "obstacles": results,
                    "data_available": bool(has_sqlite or len(_get_osm_barriers_cache()) > 0),
                },
            )
        except Exception:
            logger.exception("Obstacle viewport query failed")
            self._send_json(500, {"error": "Internal obstacle query error."})

    def _handle_geocode(self, query: str) -> None:
        from src.network.multimodal_router import search_places

        qs = parse_qs(query)
        q_str = qs.get("q", [""])[0].strip()[:100]
        try:
            limit_raw = qs.get("limit", ["10"])[0].strip()
            limit = max(1, min(50, int(limit_raw)))
        except ValueError:
            self._send_json(400, {"error": "limit must be an integer."})
            return

        try:
            places = _get_places_index()
            matches = search_places(places, q_str, limit=limit)
            self._send_json(200, {"query": q_str, "count": len(matches), "results": matches})
        except Exception:
            logger.exception("Geocode query failed")
            self._send_json(500, {"error": "Internal geocode error."})

    def _handle_validation(self) -> None:
        val_metrics = _read_optional_json(_EXPERIMENTS_DIR / "bangkok_validation_metrics.json")
        cv_metrics = _read_optional_json(_EXPERIMENTS_DIR / "cv_training_metrics.json")
        traffy_summary = _read_optional_json(_EXPERIMENTS_DIR / "traffy_summary.json")
        self._send_json(
            200,
            {
                "status": "ok",
                "validation_metrics": val_metrics,
                "cv_metrics": cv_metrics,
                "traffy_summary": traffy_summary,
            },
        )

    def do_GET(self) -> None:
        if not self._check_loopback_host():
            return
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/health":
            self._handle_health()
            return
        if path == "/api/districts":
            self._handle_districts(parsed.query)
            return
        if path == "/api/route":
            self._handle_route(parsed.query)
            return
        if path == "/api/obstacles":
            self._handle_obstacles(parsed.query)
            return
        if path == "/api/geocode":
            self._handle_geocode(parsed.query)
            return
        if path == "/api/validation":
            self._handle_validation()
            return

        return super().do_GET()


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve Bangkok Sidewalk Accessibility Explorer.")
    parser.add_argument("--port", type=int, default=8080, help="Port to serve HTTP explorer on.")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host interface to bind.")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open browser window.")
    args = parser.parse_args()

    handler = partial(AccessibilityDashboardHandler, directory=str(APP_DIR))
    server = ThreadingHTTPServer((args.host, args.port), handler)
    url = f"http://{args.host}:{args.port}/"
    logger.info("Serving Bangkok Sidewalk Accessibility Explorer at %s", url)
    logger.info(
        "REST API active: /api/health, /api/districts, /api/route, /api/obstacles, /api/geocode, /api/validation"
    )
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down dashboard server.")
        server.server_close()


if __name__ == "__main__":
    main()