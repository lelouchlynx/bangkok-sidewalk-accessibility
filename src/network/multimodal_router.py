"""
Low-RAM All-Bangkok Multimodal Router (Wheelchair, Bicycle, Ambulatory).

Supports three loading paths in priority order:
  1. Compact Colab-compiled SQLite graph (`data/processed/network/bangkok_multimodal_graph.sqlite`)
     with adjacency arrays in memory and on-demand edge geometry/metadata lookup.
  2. Compact NumPy archive (`data/processed/network/bangkok_routing_compact.npz`) + optional parquet.
  3. Existing NetworkX GeoJSON (`data/processed/osm/bangkok/bangkok_pedestrian_network_combined.geojson`).

Also exposes shared offline geocoding (`load_places_index`) and parameterized
SQLite obstacle viewport queries (`query_obstacles_sqlite`).
"""

from __future__ import annotations

from array import array
import gzip
import heapq
import json
import logging
import math
import sqlite3
import threading
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import urlparse

import numpy as np
import pandas as pd
from pyproj import Transformer

from src.network.build_graph import (
    BANGKOK_UTM_CRS,
    OBS_PENALTY_AMBULATORY,
    OBS_PENALTY_BICYCLE,
    OBS_PENALTY_WHEELCHAIR,
    TERTIARY_ROAD_CONN_WC_PENALTY,
    TERTIARY_ROAD_CONNECTOR_HIGHWAYS,
    UNSAFE_WC_ROAD_CONNECTOR_HIGHWAYS,
    build_pedestrian_graph,
)

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_SQLITE_PATH = PROJECT_ROOT / "data/processed/network/bangkok_multimodal_graph.sqlite"
DEFAULT_NPZ_PATH = PROJECT_ROOT / "data/processed/network/bangkok_routing_compact.npz"
DEFAULT_GEOJSON_PATH = PROJECT_ROOT / "data/processed/osm/bangkok/bangkok_pedestrian_network_combined.geojson"
DEFAULT_PLACES_PATH = PROJECT_ROOT / "data/processed/network/bangkok_places_index.json.gz"
DEFAULT_OBSTACLES_SQLITE_PATH = PROJECT_ROOT / "data/processed/traffy/bangkok_traffy_obstacles.sqlite"

# Realistic average travel speeds for ETA calculation
MODE_SPEED_KMH: Dict[str, float] = {
    "wheelchair": 4.2,
    "bicycle": 15.0,
    "ambulatory": 4.8,
}

VALID_MODES = frozenset({"all", "wheelchair", "bicycle", "ambulatory"})

# Empirically verified gap in bangkok_traffy_obstacles.sqlite & bangkok_multimodal_graph.sqlite:
# resolved-only Traffy tickets carry severity 0.34-0.41, while all active open
# Traffy/CV/OSM barriers carry severity >= 0.67.
RESOLVED_ONLY_OBS_SEV_MAX = 0.45

_INVALID_DISTRICT_NAMES = frozenset({"", "unknown", "bangkok", "none", "null"})


def _is_traffy_after_cv_row(
    oid: Any,
    src: Any,
    state: Any,
    desc: Any,
    photo_url: Any,
) -> bool:
    """Detect CV detections originating from post-resolution Traffy `after` photos."""
    if str(src or "").strip().lower() != "cv":
        return False
    haystack = " ".join(str(x or "").lower() for x in (oid, state, desc, photo_url))
    return "traffy_after" in haystack


def _normalize_district_name(dist: Any) -> str:
    """Normalize placeholder district strings ('unknown', 'bangkok', etc.) to ''."""
    s = str(dist or "").strip()
    if s.lower() in _INVALID_DISTRICT_NAMES:
        return ""
    return s


def _row_to_obstacle_dict(row: Tuple[Any, ...]) -> Dict[str, Any]:
    oid, src, cat, dist, state, ts, desc, photo_url, lat, lon, sev, is_open = row
    is_after_cv = _is_traffy_after_cv_row(oid, src, state, desc, photo_url)
    eff_is_open = False if is_after_cv else bool(is_open)
    eff_state = "resolved_after_photo" if is_after_cv else str(state or "")
    return {
        "id": str(oid),
        "source": str(src or "traffy"),
        "category": str(cat or "other"),
        "district_name_en": _normalize_district_name(dist),
        "state": eff_state,
        "timestamp": str(ts or ""),
        "description": str(desc or ""),
        "photo_url": _sanitize_https_url(photo_url),
        "lat": float(lat),
        "lon": float(lon),
        "severity": round(float(sev or 0.0), 3),
        "is_open": eff_is_open,
    }

# Curated real Bangkok transit stations & major landmarks used only as geocoder fallback
# when `bangkok_places_index.json.gz` has not been synced yet.
_CORE_BANGKOK_LANDMARKS: List[Dict[str, Any]] = [
    {"name": "Siam BTS", "name_th": "สยาม", "kind": "station", "district": "Pathum Wan", "lat": 13.7456, "lon": 100.5342},
    {"name": "Asok BTS / Sukhumvit MRT", "name_th": "อโศก", "kind": "station", "district": "Watthana", "lat": 13.7368, "lon": 100.5604},
    {"name": "Lumphini Park (Sala Daeng Gate)", "name_th": "สวนลุมพินี", "kind": "park", "district": "Pathum Wan", "lat": 13.7289, "lon": 100.5396},
    {"name": "Hua Lamphong Station", "name_th": "หัวลำโพง", "kind": "station", "district": "Pathum Wan", "lat": 13.7392, "lon": 100.5167},
    {"name": "Sam Yan MRT", "name_th": "สามย่าน", "kind": "station", "district": "Pathum Wan", "lat": 13.7327, "lon": 100.5297},
    {"name": "Sala Daeng BTS / Silom MRT", "name_th": "ศาลาแดง สีลม", "kind": "station", "district": "Bang Rak", "lat": 13.7285, "lon": 100.5341},
    {"name": "Chidlom BTS", "name_th": "ชิดลม", "kind": "station", "district": "Pathum Wan", "lat": 13.7441, "lon": 100.5430},
    {"name": "Phloen Chit BTS", "name_th": "เพลินจิต", "kind": "station", "district": "Pathum Wan", "lat": 13.7430, "lon": 100.5489},
    {"name": "Victory Monument BTS", "name_th": "อนุสาวรีย์ชัยสมรภูมิ", "kind": "station", "district": "Ratchathewi", "lat": 13.7627, "lon": 100.5371},
    {"name": "Phaya Thai BTS / ARL", "name_th": "พญาไท", "kind": "station", "district": "Ratchathewi", "lat": 13.7568, "lon": 100.5337},
    {"name": "Ari BTS", "name_th": "อารีย์", "kind": "station", "district": "Phaya Thai", "lat": 13.7796, "lon": 100.5447},
    {"name": "Mo Chit BTS / Chatuchak Park", "name_th": "หมอชิต จตุจักร", "kind": "station", "district": "Chatuchak", "lat": 13.8025, "lon": 100.5538},
    {"name": "Krung Thep Aphiwat Central Terminal", "name_th": "กรุงเทพอภิวัฒน์ บางซื่อ", "kind": "station", "district": "Bang Sue", "lat": 13.8041, "lon": 100.5418},
    {"name": "Tao Poon MRT", "name_th": "เตาปูน", "kind": "station", "district": "Bang Sue", "lat": 13.8062, "lon": 100.5308},
    {"name": "Yaowarat (Chinatown)", "name_th": "เยาวราช", "kind": "landmark", "district": "Samphanthawong", "lat": 13.7388, "lon": 100.5082},
    {"name": "Wat Mangkon MRT", "name_th": "วัดมังกร", "kind": "station", "district": "Pom Prap Sattru Phai", "lat": 13.7434, "lon": 100.5096},
    {"name": "Grand Palace / Sanam Luang", "name_th": "พระบรมมหาราชวัง สนามหลวง", "kind": "landmark", "district": "Phra Nakhon", "lat": 13.7563, "lon": 100.4926},
    {"name": "Khao San Road", "name_th": "ถนนข้าวสาร", "kind": "landmark", "district": "Phra Nakhon", "lat": 13.7589, "lon": 100.4974},
    {"name": "Bang Wa BTS / MRT", "name_th": "บางหว้า", "kind": "station", "district": "Phasi Charoen", "lat": 13.7208, "lon": 100.4578},
    {"name": "Tha Phra MRT", "name_th": "ท่าพระ", "kind": "station", "district": "Bangkok Yai", "lat": 13.7295, "lon": 100.4742},
    {"name": "Wongwian Yai BTS", "name_th": "วงเวียนใหญ่", "kind": "station", "district": "Thon Buri", "lat": 13.7211, "lon": 100.4952},
    {"name": "ICONSIAM", "name_th": "ไอคอนสยาม", "kind": "landmark", "district": "Khlong San", "lat": 13.7267, "lon": 100.5105},
    {"name": "Siriraj Hospital", "name_th": "โรงพยาบาลศิริราช", "kind": "hospital", "district": "Bangkok Noi", "lat": 13.7589, "lon": 100.4856},
    {"name": "Phrom Phong BTS", "name_th": "พร้อมพงษ์", "kind": "station", "district": "Khlong Toei", "lat": 13.7305, "lon": 100.5698},
    {"name": "Thong Lo BTS", "name_th": "ทองหล่อ", "kind": "station", "district": "Watthana", "lat": 13.7242, "lon": 100.5784},
    {"name": "Ekkamai BTS", "name_th": "เอกมัย", "kind": "station", "district": "Khlong Toei", "lat": 13.7196, "lon": 100.5852},
    {"name": "On Nut BTS", "name_th": "อ่อนนุช", "kind": "station", "district": "Watthana", "lat": 13.7057, "lon": 100.6011},
    {"name": "Bang Na BTS", "name_th": "บางนา", "kind": "station", "district": "Bang Na", "lat": 13.6682, "lon": 100.6047},
    {"name": "Rama IX MRT", "name_th": "พระราม 9", "kind": "station", "district": "Huai Khwang", "lat": 13.7579, "lon": 100.5653},
    {"name": "Thailand Cultural Centre MRT", "name_th": "ศูนย์วัฒนธรรมแห่งประเทศไทย", "kind": "station", "district": "Din Daeng", "lat": 13.7654, "lon": 100.5701},
    {"name": "Lak Song MRT", "name_th": "หลักสอง", "kind": "station", "district": "Bang Khae", "lat": 13.7118, "lon": 100.4086},
    {"name": "Don Mueang Airport", "name_th": "ท่าอากาศยานดอนเมือง", "kind": "airport", "district": "Don Mueang", "lat": 13.9126, "lon": 100.6068},
    {"name": "Lat Krabang ARL", "name_th": "ลาดกระบัง", "kind": "station", "district": "Lat Krabang", "lat": 13.7277, "lon": 100.7486},
]

_THREAD_LOCAL = threading.local()


def _get_utm_transformer() -> Transformer:
    t = getattr(_THREAD_LOCAL, "to_utm", None)
    if t is None:
        t = Transformer.from_crs("EPSG:4326", BANGKOK_UTM_CRS, always_xy=True)
        _THREAD_LOCAL.to_utm = t
    return t


def _sanitize_https_url(url: Any) -> str:
    """Allow only https:// URLs for external photo links to avoid javascript:/data: XSS."""
    if not url:
        return ""
    s = str(url).strip()
    if not s:
        return ""
    try:
        parsed = urlparse(s)
        if parsed.scheme.lower() == "https" and parsed.netloc:
            return s
    except Exception:
        return ""
    return ""


def _build_kdtree(xs: np.ndarray, ys: np.ndarray) -> Any:
    """Build scipy cKDTree if available; return None to fall back to vectorized NumPy."""
    if len(xs) == 0:
        return None
    try:
        from scipy.spatial import cKDTree

        coords = np.column_stack((xs, ys))
        return cKDTree(coords)
    except Exception:
        return None


def _nearest_candidates(
    kdtree: Any,
    xs: np.ndarray,
    ys: np.ndarray,
    qx: float,
    qy: float,
    k: int = 24,
) -> List[Tuple[int, float]]:
    """Return up to k nearest (node_idx, dist_m) pairs sorted by distance."""
    n = len(xs)
    if n == 0:
        return []
    k_eff = min(k, n)
    if kdtree is not None:
        dists, idxs = kdtree.query([qx, qy], k=k_eff)
        if k_eff == 1:
            return [(int(idxs), float(dists))]
        return [(int(i), float(d)) for d, i in zip(dists, idxs)]
    d_sq = (xs - qx) ** 2 + (ys - qy) ** 2
    if k_eff >= n:
        order = np.argsort(d_sq)
    else:
        part = np.argpartition(d_sq, k_eff - 1)[:k_eff]
        order = part[np.argsort(d_sq[part])]
    return [(int(i), float(math.sqrt(float(d_sq[i])))) for i in order]


def _format_highway_label(hw: str) -> str:
    h = (hw or "path").strip().lower()
    mapping = {
        "sidewalk": "sidewalk",
        "footway": "footpath",
        "pedestrian": "pedestrian zone",
        "pedestrian_mall": "pedestrian street",
        "crossing": "crossing",
        "cycleway": "bike lane",
        "path": "shared path",
        "steps": "stairway",
        "stairs": "stairway",
        "living_street": "shared street",
        "residential": "local street",
        "service": "service lane",
        "tertiary": "minor road",
        "secondary": "arterial road",
        "primary": "major road",
        "road_connector": "road connector",
    }
    return mapping.get(h, h.replace("_", " "))


def _mode_badge(ev_class: str, hw: str, is_stair: bool, is_road_conn: bool, mode: str) -> str:
    if is_stair:
        return "bike_ramp_stair" if mode == "bicycle" else "stairs"
    if ev_class == "verified_wheelchair":
        return "verified_wheelchair"
    if hw == "cycleway":
        return "bicycle_infra"
    if ev_class == "bicycle_shared_evidence":
        return "bicycle_shared"
    if is_road_conn:
        return "roadway_connector"
    return "unverified"


def _build_turn_by_turn(edge_records: List[Dict[str, Any]], mode: str) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Group consecutive edges on the same street/corridor into concise directions & warnings."""
    if not edge_records:
        return [], []

    steps: List[Dict[str, Any]] = []
    warnings_set: List[str] = []

    def add_warning(msg: str) -> None:
        if msg and msg not in warnings_set:
            warnings_set.append(msg)

    road_conn_m = 0.0
    tert_road_conn_m = 0.0
    unverified_m = 0.0
    obs_edges = 0
    stairs_n = 0
    bike_ramp_stairs_n = 0

    for rec in edge_records:
        raw_name = (rec.get("name") or "").strip()
        hw = (rec.get("highway") or "").strip().lower()
        surf = (rec.get("surface") or "unknown").strip().lower()
        ev = (rec.get("ev_class") or "walkable_unverified").strip().lower()
        length_m = float(rec.get("length_m") or 0.0)
        obs_sev = float(rec.get("obs_sev") or 0.0)
        obs_cats = (rec.get("obs_cats") or "").strip()
        is_stair = bool(rec.get("is_stair"))
        is_road_conn = bool(rec.get("is_road_conn"))

        if is_road_conn:
            road_conn_m += length_m
            if hw in TERTIARY_ROAD_CONNECTOR_HIGHWAYS:
                tert_road_conn_m += length_m
        if ev == "walkable_unverified":
            unverified_m += length_m
        if obs_sev > 0:
            obs_edges += 1
        if is_stair:
            stairs_n += 1
            if mode == "bicycle":
                bike_ramp_stairs_n += 1

        display_name = raw_name if raw_name else f"Unnamed {_format_highway_label(hw)}"
        badge = _mode_badge(ev, hw, is_stair, is_road_conn, mode)

        step_warn = ""
        if is_stair and mode == "bicycle":
            step_warn = "Use bicycle wheeling ramp channel on stairs."
        elif is_stair:
            step_warn = "Stairway segment."
        elif obs_sev >= 0.4:
            label = obs_cats.replace("_", " ") if obs_cats else "reported obstruction"
            step_warn = f"Caution: {label} reported nearby."
        elif is_road_conn and mode == "wheelchair":
            if hw in TERTIARY_ROAD_CONNECTOR_HIGHWAYS:
                step_warn = "Tertiary roadway connector without confirmed separate sidewalk (2.5x wheelchair penalty)."
            else:
                step_warn = "Roadway connector without confirmed separate sidewalk."

        if steps and steps[-1]["street_name"] == display_name and steps[-1]["badge"] == badge:
            steps[-1]["distance_m"] = round(steps[-1]["distance_m"] + length_m, 1)
            if step_warn and not steps[-1]["warning"]:
                steps[-1]["warning"] = step_warn
        else:
            verb = "Start on" if not steps else "Continue onto"
            if is_stair and mode == "bicycle":
                verb = "Use bike ramp stairs at"
            elif is_stair:
                verb = "Take stairs at"
            steps.append({
                "instruction": f"{verb} {display_name}",
                "street_name": display_name,
                "distance_m": round(length_m, 1),
                "highway": hw or "path",
                "surface": surf if surf and surf != "none" else "unknown",
                "badge": badge,
                "warning": step_warn,
            })

    # Refresh instruction distance phrasing cleanly without duplicating numbers
    total_m = sum(float(r.get("length_m") or 0.0) for r in edge_records)
    if mode == "wheelchair":
        if tert_road_conn_m > 0:
            add_warning(
                f"Includes ~{round(tert_road_conn_m)} m along tertiary roadway connectors without confirmed sidewalks (2.5x penalized)."
            )
        if road_conn_m > tert_road_conn_m:
            add_warning(f"Includes ~{round(road_conn_m - tert_road_conn_m)} m along other roadway connectors with unconfirmed sidewalks.")
        if total_m > 0 and (unverified_m / total_m) > 0.5:
            add_warning("Most segments lack verified width/curb tags in OpenStreetMap — proceed with caution.")
    if mode == "bicycle" and bike_ramp_stairs_n > 0:
        add_warning(f"Uses {bike_ramp_stairs_n} stairway bicycle ramp channel(s); dismount to wheel bike.")
    if mode == "ambulatory" and stairs_n > 0:
        add_warning(f"Traverses {stairs_n} stairway segment(s).")
    if obs_edges > 0:
        add_warning(f"Passes {obs_edges} segment(s) with reported Traffy Fondue / CV obstructions.")

    return steps, warnings_set


class BangkokMultimodalRouter:
    """
    Low-memory A* multimodal router over compact SQLite, NPZ, or NetworkX graphs.

    Adjacency structure uses contiguous int node IDs `0..N-1` and compact tuple
    entries `(neighbor_idx, edge_id, length_m, w_wc, w_bike, w_amb, obs_sev, flags)`
    where bitflags encode:
      bit 0 (1): wc_ok
      bit 1 (2): bike_ok
      bit 2 (4): amb_ok
      bit 3 (8): is_stair
      bit 4 (16): is_road_conn
    """

    FLAG_WC_OK = 1
    FLAG_BIKE_OK = 2
    FLAG_AMB_OK = 4
    FLAG_STAIR = 8
    FLAG_ROAD_CONN = 16

    def __init__(
        self,
        sqlite_path: Optional[Path] = None,
        npz_path: Optional[Path] = None,
        geojson_path: Optional[Path] = None,
        nx_graph: Optional[Any] = None,
    ) -> None:
        self.engine = "unloaded"
        self.sqlite_path: Optional[Path] = None
        self._thread_local = threading.local()

        self.node_lats: np.ndarray = np.empty(0, dtype=np.float64)
        self.node_lons: np.ndarray = np.empty(0, dtype=np.float64)
        self.node_xs: np.ndarray = np.empty(0, dtype=np.float64)
        self.node_ys: np.ndarray = np.empty(0, dtype=np.float64)
        self._kdtree: Any = None
        # adj[u] = list of (v, eid, len_m, w_wc, w_bike, w_amb, obs_sev, flags)
        self.adj: List[List[Tuple[int, int, float, float, float, float, float, int]]] = []
        # Used only for non-SQLite backends (NPZ or NetworkX fallback)
        self._edge_meta: Optional[Dict[int, Dict[str, Any]]] = None
        self.has_obstacles: bool = False
        self.node_count: int = 0
        self.edge_count: int = 0

        # Admissible heuristic scale factors (min w / length_m per mode)
        self._h_scale: Dict[str, float] = {"wheelchair": 0.90, "bicycle": 0.85, "ambulatory": 1.00}
        # Per-mode connected component IDs (`array('I')`, 0 = no traversable edge)
        self._mode_comp: Dict[str, array] = {}

        if nx_graph is not None:
            self._load_from_networkx(nx_graph)
            return

        sq = Path(sqlite_path) if sqlite_path is not None else DEFAULT_SQLITE_PATH
        if sq.is_file():
            self._load_from_sqlite(sq)
            return

        np_p = Path(npz_path) if npz_path is not None else DEFAULT_NPZ_PATH
        if np_p.is_file():
            self._load_from_npz(np_p)
            return

        gj = Path(geojson_path) if geojson_path is not None else DEFAULT_GEOJSON_PATH
        if gj.is_file():
            from src.geospatial.load import load_bangkok_layers

            if gj.name == "bangkok_pedestrian_network_combined.geojson" and (gj.parent / "bangkok_districts_accessibility_scored.geojson").exists():
                layers = load_bangkok_layers(gj.parent, to_utm=False)
                gdf = layers["combined_network"]
            else:
                import geopandas as gpd

                gdf = gpd.read_file(gj)
            G = build_pedestrian_graph(gdf, snap_tolerance_m=2.5)
            self._load_from_networkx(G)
            return

        raise FileNotFoundError(
            "No Bangkok routing graph found (checked SQLite, NPZ, and combined GeoJSON)."
        )

    def _get_sqlite_conn(self) -> sqlite3.Connection:
        conn = getattr(self._thread_local, "conn", None)
        if conn is None:
            assert self.sqlite_path is not None
            conn = sqlite3.connect(f"file:{self.sqlite_path}?mode=ro", uri=True, check_same_thread=False)
            self._thread_local.conn = conn
        return conn

    def close(self) -> None:
        conn = getattr(self._thread_local, "conn", None)
        if conn is not None:
            conn.close()
            self._thread_local.conn = None

    def _load_from_sqlite(self, db_path: Path) -> None:
        self.sqlite_path = db_path.resolve()
        conn = sqlite3.connect(f"file:{self.sqlite_path}?mode=ro", uri=True)
        try:
            cur = conn.cursor()
            nodes = cur.execute("SELECT id, lat, lon, x, y FROM nodes ORDER BY id").fetchall()
            n = len(nodes)
            id_to_idx: Dict[int, int] = {}
            lats = np.empty(n, dtype=np.float64)
            lons = np.empty(n, dtype=np.float64)
            xs = np.empty(n, dtype=np.float64)
            ys = np.empty(n, dtype=np.float64)
            need_utm = False
            for i, (nid, lat, lon, x, y) in enumerate(nodes):
                id_to_idx[int(nid)] = i
                lats[i] = float(lat)
                lons[i] = float(lon)
                if x is None or y is None:
                    need_utm = True
                    xs[i] = 0.0
                    ys[i] = 0.0
                else:
                    xs[i] = float(x)
                    ys[i] = float(y)
            if need_utm and n > 0:
                xs_t, ys_t = _get_utm_transformer().transform(lons, lats)
                xs = np.asarray(xs_t, dtype=np.float64)
                ys = np.asarray(ys_t, dtype=np.float64)

            adj: List[List[Tuple[int, int, float, float, float, float, float, int]]] = [[] for _ in range(n)]
            min_wc = 1.0
            min_bike = 1.0
            min_amb = 1.0
            has_obs = False
            edge_count = 0

            rows = cur.execute(
                "SELECT id, u, v, length_m, highway, wc_ok, bike_ok, amb_ok, w_wc, w_bike, w_amb, "
                "obs_sev, is_stair, is_road_conn FROM edges"
            )
            blocked_unsafe_rc = 0
            penalized_tert_rc = 0
            zeroed_resolved_obs = 0
            for (
                eid,
                u_raw,
                v_raw,
                length_m,
                highway,
                wc_ok,
                bike_ok,
                amb_ok,
                w_wc,
                w_bike,
                w_amb,
                obs_sev,
                is_stair,
                is_road_conn,
            ) in rows:
                u = id_to_idx.get(int(u_raw))
                v = id_to_idx.get(int(v_raw))
                if u is None or v is None or u == v:
                    continue
                lm = float(length_m or 0.0)
                if lm <= 0.0:
                    continue
                hw_norm = str(highway or "").strip().lower()
                is_rc = bool(is_road_conn)

                sev = float(min(1.0, max(0.0, float(obs_sev or 0.0))))
                if 0.0 < sev <= RESOLVED_ONLY_OBS_SEV_MAX:
                    # Resolved-only Traffy tickets (0.34-0.41 in SQLite) incur zero active routing penalty.
                    sev = 0.0
                    zeroed_resolved_obs += 1
                elif sev > 0.0:
                    has_obs = True

                wc_allowed = bool(wc_ok)
                if wc_allowed and is_rc and hw_norm in UNSAFE_WC_ROAD_CONNECTOR_HIGHWAYS:
                    wc_allowed = False
                    blocked_unsafe_rc += 1

                flags = 0
                if wc_allowed:
                    flags |= self.FLAG_WC_OK
                if bike_ok:
                    flags |= self.FLAG_BIKE_OK
                if amb_ok:
                    flags |= self.FLAG_AMB_OK
                if is_stair:
                    flags |= self.FLAG_STAIR
                if is_rc:
                    flags |= self.FLAG_ROAD_CONN

                wwc = float(w_wc) if (wc_allowed and w_wc is not None and float(w_wc) > 0) else lm
                if wc_allowed and is_rc and hw_norm in TERTIARY_ROAD_CONNECTOR_HIGHWAYS:
                    wwc *= TERTIARY_ROAD_CONN_WC_PENALTY
                    penalized_tert_rc += 1
                wbike = float(w_bike) if (bike_ok and w_bike is not None and float(w_bike) > 0) else lm
                wamb = float(w_amb) if (amb_ok and w_amb is not None and float(w_amb) > 0) else lm

                if wc_allowed:
                    min_wc = min(min_wc, wwc / lm)
                if bike_ok:
                    min_bike = min(min_bike, wbike / lm)
                if amb_ok:
                    min_amb = min(min_amb, wamb / lm)

                entry_uv = (v, int(eid), lm, wwc, wbike, wamb, sev, flags)
                entry_vu = (u, int(eid), lm, wwc, wbike, wamb, sev, flags)
                adj[u].append(entry_uv)
                adj[v].append(entry_vu)
                edge_count += 1

            del id_to_idx
            self.node_lats = lats
            self.node_lons = lons
            self.node_xs = xs
            self.node_ys = ys
            self._kdtree = _build_kdtree(xs, ys)
            self.adj = adj
            self._edge_meta = None
            self.has_obstacles = has_obs
            self.node_count = n
            self.edge_count = edge_count
            self._h_scale = {
                "wheelchair": max(0.0, min(1.0, min_wc)),
                "bicycle": max(0.0, min(1.0, min_bike)),
                "ambulatory": max(0.0, min(1.0, min_amb)),
            }
            self._build_mode_components()
            self.engine = "sqlite_astar"
            logger.info(
                "Loaded compact SQLite multimodal graph: %d nodes, %d edges "
                "(obstacles=%s, blocked_unsafe_rc=%d, penalized_tert_rc=%d, zeroed_resolved_obs=%d)",
                self.node_count,
                self.edge_count,
                self.has_obstacles,
                blocked_unsafe_rc,
                penalized_tert_rc,
                zeroed_resolved_obs,
            )
        finally:
            conn.close()

    def _load_from_npz(self, npz_path: Path) -> None:
        data = np.load(npz_path, allow_pickle=False)
        lats = np.asarray(data["node_lats"], dtype=np.float64)
        lons = np.asarray(data["node_lons"], dtype=np.float64)
        if "node_xs" in data and "node_ys" in data:
            xs = np.asarray(data["node_xs"], dtype=np.float64)
            ys = np.asarray(data["node_ys"], dtype=np.float64)
        else:
            xs_t, ys_t = _get_utm_transformer().transform(lons, lats)
            xs = np.asarray(xs_t, dtype=np.float64)
            ys = np.asarray(ys_t, dtype=np.float64)

        n = len(lats)
        us = np.asarray(data["edge_u"], dtype=np.int64)
        vs = np.asarray(data["edge_v"], dtype=np.int64)
        lens = np.asarray(data["length_m"], dtype=np.float64)
        wc_ok = np.asarray(data["wc_ok"], dtype=bool) if "wc_ok" in data else np.ones(len(us), dtype=bool)
        bike_ok = np.asarray(data["bike_ok"], dtype=bool) if "bike_ok" in data else np.ones(len(us), dtype=bool)
        amb_ok = np.asarray(data["amb_ok"], dtype=bool) if "amb_ok" in data else np.ones(len(us), dtype=bool)
        w_wc = np.asarray(data["w_wc"], dtype=np.float64) if "w_wc" in data else lens
        w_bike = np.asarray(data["w_bike"], dtype=np.float64) if "w_bike" in data else lens
        w_amb = np.asarray(data["w_amb"], dtype=np.float64) if "w_amb" in data else lens
        obs_sev = np.asarray(data["obs_sev"], dtype=np.float64) if "obs_sev" in data else np.zeros(len(us), dtype=np.float64)
        is_stair = np.asarray(data["is_stair"], dtype=bool) if "is_stair" in data else np.zeros(len(us), dtype=bool)
        is_road = np.asarray(data["is_road_conn"], dtype=bool) if "is_road_conn" in data else np.zeros(len(us), dtype=bool)

        adj: List[List[Tuple[int, int, float, float, float, float, float, int]]] = [[] for _ in range(n)]
        meta: Dict[int, Dict[str, Any]] = {}
        min_wc, min_bike, min_amb = 1.0, 1.0, 1.0
        has_obs = False

        for eid in range(len(us)):
            u, v = int(us[eid]), int(vs[eid])
            if u == v or u < 0 or v < 0 or u >= n or v >= n:
                continue
            lm = float(lens[eid])
            if lm <= 0.0:
                continue
            sev = float(min(1.0, max(0.0, float(obs_sev[eid]))))
            if sev > 0:
                has_obs = True
            flags = 0
            if wc_ok[eid]:
                flags |= self.FLAG_WC_OK
                min_wc = min(min_wc, float(w_wc[eid]) / lm)
            if bike_ok[eid]:
                flags |= self.FLAG_BIKE_OK
                min_bike = min(min_bike, float(w_bike[eid]) / lm)
            if amb_ok[eid]:
                flags |= self.FLAG_AMB_OK
                min_amb = min(min_amb, float(w_amb[eid]) / lm)
            if is_stair[eid]:
                flags |= self.FLAG_STAIR
            if is_road[eid]:
                flags |= self.FLAG_ROAD_CONN

            adj[u].append((v, eid, lm, float(w_wc[eid]), float(w_bike[eid]), float(w_amb[eid]), sev, flags))
            adj[v].append((u, eid, lm, float(w_wc[eid]), float(w_bike[eid]), float(w_amb[eid]), sev, flags))
            meta[eid] = {
                "name": "",
                "highway": "steps" if is_stair[eid] else ("road_connector" if is_road[eid] else "path"),
                "surface": "unknown",
                "width_m": None,
                "ev_class": "walkable_unverified",
                "obs_cats": "",
                "coords": [(float(lats[u]), float(lons[u])), (float(lats[v]), float(lons[v]))],
                "is_stair": bool(is_stair[eid]),
                "is_road_conn": bool(is_road[eid]),
                "length_m": lm,
                "obs_sev": sev,
            }

        self.node_lats = lats
        self.node_lons = lons
        self.node_xs = xs
        self.node_ys = ys
        self._kdtree = _build_kdtree(xs, ys)
        self.adj = adj
        self._edge_meta = meta
        self.has_obstacles = has_obs
        self.node_count = n
        self.edge_count = len(meta)
        self._h_scale = {
            "wheelchair": max(0.0, min(1.0, min_wc)),
            "bicycle": max(0.0, min(1.0, min_bike)),
            "ambulatory": max(0.0, min(1.0, min_amb)),
        }
        self._build_mode_components()
        self.engine = "npz_astar"

    def _load_from_networkx(self, G: Any) -> None:
        nodes = list(G.nodes(data=True))
        n = len(nodes)
        key_to_idx: Dict[Any, int] = {}
        lats = np.empty(n, dtype=np.float64)
        lons = np.empty(n, dtype=np.float64)
        xs = np.empty(n, dtype=np.float64)
        ys = np.empty(n, dtype=np.float64)
        for i, (key, nd) in enumerate(nodes):
            key_to_idx[key] = i
            lats[i] = float(nd.get("lat", 0.0))
            lons[i] = float(nd.get("lon", 0.0))
            xs[i] = float(nd.get("x", 0.0))
            ys[i] = float(nd.get("y", 0.0))

        adj: List[List[Tuple[int, int, float, float, float, float, float, int]]] = [[] for _ in range(n)]
        meta: Dict[int, Dict[str, Any]] = {}
        min_wc, min_bike, min_amb = 1.0, 1.0, 1.0
        has_obs = False
        eid = 0

        for u_key, v_key, ed in G.edges(data=True):
            u = key_to_idx[u_key]
            v = key_to_idx[v_key]
            if u == v:
                continue
            lm = float(ed.get("length_m", 0.0) or 0.0)
            if lm <= 0.0:
                continue
            hw_norm = str(ed.get("highway") or ed.get("network_type") or "path").strip().lower()
            is_road = bool(ed.get("is_road_connector", False))
            wc_ok = bool(ed.get("wheelchair_traversable", False)) and ed.get("weight_wheelchair") is not None
            if wc_ok and is_road and hw_norm in UNSAFE_WC_ROAD_CONNECTOR_HIGHWAYS:
                wc_ok = False
            bike_ok = bool(ed.get("bicycle_traversable", wc_ok))
            amb_ok = True
            is_stair = bool(ed.get("is_stair", ed.get("network_type") == "stairs"))
            sev = float(min(1.0, max(0.0, float(ed.get("obstacle_severity", 0.0) or 0.0))))
            if sev > 0:
                has_obs = True

            wwc = float(ed.get("weight_wheelchair")) if wc_ok and ed.get("weight_wheelchair") is not None else lm
            if wc_ok and is_road and hw_norm in TERTIARY_ROAD_CONNECTOR_HIGHWAYS:
                wwc *= TERTIARY_ROAD_CONN_WC_PENALTY
            wbike = float(ed.get("weight_bicycle")) if bike_ok and ed.get("weight_bicycle") is not None else lm
            wamb = float(ed.get("weight_ambulatory", lm))

            flags = self.FLAG_AMB_OK
            if wc_ok:
                flags |= self.FLAG_WC_OK
                min_wc = min(min_wc, wwc / lm)
            if bike_ok:
                flags |= self.FLAG_BIKE_OK
                min_bike = min(min_bike, wbike / lm)
            min_amb = min(min_amb, wamb / lm)
            if is_stair:
                flags |= self.FLAG_STAIR
            if is_road:
                flags |= self.FLAG_ROAD_CONN

            coords = ed.get("coords_latlon") or [(float(lats[u]), float(lons[u])), (float(lats[v]), float(lons[v]))]
            adj[u].append((v, eid, lm, wwc, wbike, wamb, sev, flags))
            adj[v].append((u, eid, lm, wwc, wbike, wamb, sev, flags))
            meta[eid] = {
                "name": str(ed.get("name") or ""),
                "highway": str(ed.get("highway") or ed.get("network_type") or "path"),
                "surface": str(ed.get("surface") or "unknown"),
                "width_m": ed.get("width_m"),
                "ev_class": str(ed.get("accessibility_evidence_class") or "walkable_unverified"),
                "obs_cats": str(ed.get("obstacle_categories") or ""),
                "coords": [(float(pt[0]), float(pt[1])) for pt in coords],
                "is_stair": is_stair,
                "is_road_conn": is_road,
                "length_m": lm,
                "obs_sev": sev,
            }
            eid += 1

        self.node_lats = lats
        self.node_lons = lons
        self.node_xs = xs
        self.node_ys = ys
        self._kdtree = _build_kdtree(xs, ys)
        self.adj = adj
        self._edge_meta = meta
        self.has_obstacles = has_obs
        self.node_count = n
        self.edge_count = eid
        self._h_scale = {
            "wheelchair": max(0.0, min(1.0, min_wc)),
            "bicycle": max(0.0, min(1.0, min_bike)),
            "ambulatory": max(0.0, min(1.0, min_amb)),
        }
        self._build_mode_components()
        self.engine = "networkx_astar"

    def _build_mode_components(self) -> None:
        """Compute O(N+E) compact uint32 connected component IDs per routing mode."""
        n = self.node_count
        adj = self.adj
        mode_flags = (
            ("wheelchair", self.FLAG_WC_OK),
            ("bicycle", self.FLAG_BIKE_OK),
            ("ambulatory", self.FLAG_AMB_OK),
        )
        comps: Dict[str, array] = {}
        for mode_name, req_flag in mode_flags:
            comp = array("I", [0]) * n
            cid = 0
            for start in range(n):
                if comp[start] != 0:
                    continue
                edges_s = adj[start]
                if not edges_s:
                    continue
                has_mode = False
                for e in edges_s:
                    if e[7] & req_flag:
                        has_mode = True
                        break
                if not has_mode:
                    continue
                cid += 1
                comp[start] = cid
                stack = [start]
                while stack:
                    u = stack.pop()
                    for e in adj[u]:
                        if e[7] & req_flag:
                            v = e[0]
                            if comp[v] == 0:
                                comp[v] = cid
                                stack.append(v)
            comps[mode_name] = comp
        self._mode_comp = comps

    def _fetch_edge_metadata(self, edge_ids: Sequence[int]) -> Dict[int, Dict[str, Any]]:
        if not edge_ids:
            return {}
        if self._edge_meta is not None:
            return {eid: self._edge_meta[eid] for eid in edge_ids if eid in self._edge_meta}

        # SQLite on-demand lookup for path edges only
        conn = self._get_sqlite_conn()
        result: Dict[int, Dict[str, Any]] = {}
        unique_ids = list(dict.fromkeys(int(e) for e in edge_ids))
        placeholders = ",".join("?" for _ in unique_ids)
        sql = (
            f"SELECT id, length_m, name, highway, surface, width_m, ev_class, "
            f"obs_sev, obs_cats, is_stair, is_road_conn, coords_json "
            f"FROM edges WHERE id IN ({placeholders})"
        )
        for row in conn.execute(sql, unique_ids):
            eid, lm, name, hw, surf, width_m, ev, obs_sev, obs_cats, is_stair, is_road_conn, coords_json = row
            coords: List[Tuple[float, float]] = []
            if coords_json:
                try:
                    parsed = json.loads(coords_json)
                    if isinstance(parsed, list):
                        coords = [(float(p[0]), float(p[1])) for p in parsed if len(p) >= 2]
                except Exception:
                    coords = []
            raw_sev = float(obs_sev or 0.0)
            eff_sev = 0.0 if (0.0 < raw_sev <= RESOLVED_ONLY_OBS_SEV_MAX) else raw_sev
            result[int(eid)] = {
                "name": str(name or ""),
                "highway": str(hw or "path"),
                "surface": str(surf or "unknown"),
                "width_m": float(width_m) if width_m is not None else None,
                "ev_class": str(ev or "walkable_unverified"),
                "obs_sev": eff_sev,
                "obs_cats": str(obs_cats or "") if eff_sev > 0.0 else "",
                "is_stair": bool(is_stair),
                "is_road_conn": bool(is_road_conn),
                "length_m": float(lm or 0.0),
                "coords": coords,
            }
        return result

    def _run_astar(
        self,
        start: int,
        goal: int,
        mode: str,
        avoid_obstacles: bool,
    ) -> Optional[List[Tuple[int, int, int]]]:
        """Run A* for a mode, returning list of (u, v, edge_id) or None if unreachable."""
        if start == goal:
            return []
        if mode == "wheelchair":
            req_flag = self.FLAG_WC_OK
            obs_mult = OBS_PENALTY_WHEELCHAIR if avoid_obstacles else 0.0
            w_idx = 3
        elif mode == "bicycle":
            req_flag = self.FLAG_BIKE_OK
            obs_mult = OBS_PENALTY_BICYCLE if avoid_obstacles else 0.0
            w_idx = 4
        else:
            req_flag = self.FLAG_AMB_OK
            obs_mult = OBS_PENALTY_AMBULATORY if avoid_obstacles else 0.0
            w_idx = 5

        h_scale = self._h_scale.get(mode, 0.85)
        gx = float(self.node_xs[goal])
        gy = float(self.node_ys[goal])
        xs = self.node_xs
        ys = self.node_ys
        adj = self.adj

        g_score: Dict[int, float] = {start: 0.0}
        came_from: Dict[int, Tuple[int, int]] = {}
        h0 = h_scale * math.hypot(float(xs[start]) - gx, float(ys[start]) - gy)
        heap: List[Tuple[float, float, int]] = [(h0, 0.0, start)]
        closed: set[int] = set()

        while heap:
            _, cur_g, u = heapq.heappop(heap)
            if u in closed:
                continue
            if u == goal:
                path: List[Tuple[int, int, int]] = []
                cur = goal
                while cur in came_from:
                    prev, eid = came_from[cur]
                    path.append((prev, cur, eid))
                    cur = prev
                path.reverse()
                return path
            closed.add(u)
            for edge in adj[u]:
                v = edge[0]
                if v in closed or not (edge[7] & req_flag):
                    continue
                base_w = edge[w_idx]
                step_w = base_w * (1.0 + obs_mult * edge[6]) if obs_mult > 0.0 else base_w
                cand_g = cur_g + step_w
                if cand_g < g_score.get(v, float("inf")):
                    g_score[v] = cand_g
                    came_from[v] = (u, edge[1])
                    h = h_scale * math.hypot(float(xs[v]) - gx, float(ys[v]) - gy)
                    heapq.heappush(heap, (cand_g + h, cand_g, v))
        return None

    def _summarize_path(
        self,
        path_edges: List[Tuple[int, int, int]],
        mode: str,
    ) -> Dict[str, Any]:
        eids = [eid for _, _, eid in path_edges]
        meta_map = self._fetch_edge_metadata(eids)

        total_m = 0.0
        stairs_traversed = 0
        verified_wc_m = 0.0
        bike_shared_m = 0.0
        bike_infra_m = 0.0
        road_conn_m = 0.0
        road_with_sidewalk_m = 0.0
        unverified_m = 0.0
        inaccessible_m = 0.0
        barrier_stairs_m = 0.0
        other_m = 0.0
        obs_exposure_count = 0
        coords_segments: List[List[Tuple[float, float]]] = []
        edge_records: List[Dict[str, Any]] = []

        for u, v, eid in path_edges:
            m = meta_map.get(eid)
            if not m:
                continue
            lm = float(m["length_m"])
            ev = str(m["ev_class"]).lower()
            hw = str(m["highway"]).lower()
            total_m += lm
            if m["is_stair"]:
                stairs_traversed += 1
            if m["obs_sev"] > 0:
                obs_exposure_count += 1
            if hw == "cycleway":
                bike_infra_m += lm

            # Mutually exclusive partition by actual edge class (never subtracted)
            if m["is_road_conn"]:
                road_conn_m += lm
            elif m["is_stair"] and ev not in ("verified_wheelchair", "bicycle_shared_evidence"):
                barrier_stairs_m += lm
            elif ev == "verified_wheelchair":
                verified_wc_m += lm
            elif ev == "bicycle_shared_evidence":
                bike_shared_m += lm
            elif ev == "inaccessible":
                inaccessible_m += lm
            elif ev == "road_with_sidewalk":
                road_with_sidewalk_m += lm
            elif ev == "walkable_unverified":
                unverified_m += lm
            else:
                other_m += lm

            coords = m.get("coords") or [
                (float(self.node_lats[u]), float(self.node_lons[u])),
                (float(self.node_lats[v]), float(self.node_lons[v])),
            ]
            # Keep polyline orientation aligned with travel direction (u -> v)
            if len(coords) >= 2:
                d_start = (coords[0][0] - self.node_lats[u]) ** 2 + (coords[0][1] - self.node_lons[u]) ** 2
                d_end = (coords[-1][0] - self.node_lats[u]) ** 2 + (coords[-1][1] - self.node_lons[u]) ** 2
                if d_end < d_start:
                    coords = list(reversed(coords))
            coords_segments.append(coords)
            edge_records.append(m)

        speed_kmh = MODE_SPEED_KMH.get(mode, 4.8)
        duration_min = (total_m / 1000.0) / speed_kmh * 60.0 if speed_kmh > 0 else 0.0
        turn_by_turn, warnings = _build_turn_by_turn(edge_records, mode)

        return {
            "distance_m": round(total_m, 2),
            "estimated_duration_min": round(duration_min, 1),
            "edge_count": len(path_edges),
            "stairs_traversed": stairs_traversed,
            "verified_wheelchair_m": round(verified_wc_m, 2),
            "bicycle_shared_m": round(bike_shared_m, 2),
            "bicycle_infra_m": round(bike_infra_m, 2),
            "road_with_sidewalk_m": round(road_with_sidewalk_m, 2),
            "roadway_connector_m": round(road_conn_m, 2),
            "walkable_unverified_m": round(unverified_m, 2),
            "inaccessible_m": round(inaccessible_m, 2),
            "barrier_stairs_m": round(barrier_stairs_m, 2),
            "other_evidence_m": round(other_m, 2),
            "obstacle_exposure_count": obs_exposure_count,
            "coords_segments": coords_segments,
            "turn_by_turn": turn_by_turn,
            "warnings": warnings,
        }

    def _has_mode_edge(self, node_idx: int, req_flag: int) -> bool:
        return any(edge[7] & req_flag for edge in self.adj[node_idx])

    def _find_mode_route(
        self,
        orig_cands: List[Tuple[int, float]],
        dest_cands: List[Tuple[int, float]],
        mode: str,
        avoid_obstacles: bool,
    ) -> Tuple[Optional[List[Tuple[int, int, int]]], float, float]:
        req_flag = (
            self.FLAG_WC_OK
            if mode == "wheelchair"
            else (self.FLAG_BIKE_OK if mode == "bicycle" else self.FLAG_AMB_OK)
        )
        valid_o = [(n, d) for n, d in orig_cands if self._has_mode_edge(n, req_flag)]
        valid_d = [(n, d) for n, d in dest_cands if self._has_mode_edge(n, req_flag)]
        if not valid_o or not valid_d:
            return None, float("inf"), float("inf")

        # Try closest pairs first (fast path hits immediately on connected graphs),
        # skipping disconnected node pairs in O(1) using precomputed component IDs.
        comp = self._mode_comp.get(mode)
        for u, du in valid_o[:6]:
            cu = comp[u] if comp is not None else 1
            if cu == 0:
                continue
            for v, dv in valid_d[:6]:
                if u == v:
                    continue
                if comp is not None and comp[v] != cu:
                    continue
                path = self._run_astar(u, v, mode=mode, avoid_obstacles=avoid_obstacles)
                if path is not None:
                    return path, round(du, 2), round(dv, 2)
        return None, round(valid_o[0][1], 2), round(valid_d[0][1], 2)

    def route(
        self,
        orig_latlon: Tuple[float, float],
        dest_latlon: Tuple[float, float],
        mode: str = "all",
        avoid_obstacles: bool = True,
    ) -> Dict[str, Any]:
        """Compute multimodal route(s) between orig_latlon and dest_latlon."""
        mode_norm = str(mode or "all").strip().lower()
        if mode_norm not in VALID_MODES:
            raise ValueError(f"Unsupported routing mode: {mode_norm}")

        if self.node_count == 0 or self.edge_count == 0:
            return {
                "origin_latlon": list(orig_latlon),
                "dest_latlon": list(dest_latlon),
                "snap_distance_origin_m": None,
                "snap_distance_dest_m": None,
                "reachable_ambulatory": False,
                "reachable_wheelchair": False,
                "reachable_bicycle": False,
                "ambulatory": None,
                "wheelchair": None,
                "bicycle": None,
                "detour_ratio": None,
                "detour_extra_m": None,
                "stairs_avoided": 0,
                "avoid_obstacles": bool(avoid_obstacles),
                "obstacles_avoided_count": 0,
                "requested_mode": mode_norm,
                "engine": self.engine,
            }

        t = _get_utm_transformer()
        ox, oy = t.transform(float(orig_latlon[1]), float(orig_latlon[0]))
        dx, dy = t.transform(float(dest_latlon[1]), float(dest_latlon[0]))

        orig_cands = _nearest_candidates(self._kdtree, self.node_xs, self.node_ys, ox, oy, k=20)
        dest_cands = _nearest_candidates(self._kdtree, self.node_xs, self.node_ys, dx, dy, k=20)

        modes_to_compute = ["ambulatory", "wheelchair", "bicycle"] if mode_norm == "all" else [mode_norm]
        # Always compute ambulatory alongside wheelchair when comparing detour ratio
        if mode_norm == "wheelchair" and "ambulatory" not in modes_to_compute:
            modes_to_compute.append("ambulatory")

        raw_paths: Dict[str, Optional[List[Tuple[int, int, int]]]] = {}
        results: Dict[str, Optional[Dict[str, Any]]] = {"ambulatory": None, "wheelchair": None, "bicycle": None}
        snap_o = round(orig_cands[0][1], 2) if orig_cands else None
        snap_d = round(dest_cands[0][1], 2) if dest_cands else None

        for m in modes_to_compute:
            p, so, sd = self._find_mode_route(orig_cands, dest_cands, mode=m, avoid_obstacles=bool(avoid_obstacles))
            raw_paths[m] = p
            if p is not None:
                results[m] = self._summarize_path(p, mode=m)
                if m == "ambulatory" or snap_o is None:
                    snap_o, snap_d = so, sd

        # Measure how many obstacle-exposed segments avoidance saved on the primary mode
        obstacles_avoided_count = 0
        if avoid_obstacles and self.has_obstacles:
            check_mode = "wheelchair" if results["wheelchair"] is not None else (
                "bicycle" if results["bicycle"] is not None else "ambulatory"
            )
            if results[check_mode] is not None:
                unpen_path, _, _ = self._find_mode_route(orig_cands, dest_cands, mode=check_mode, avoid_obstacles=False)
                if unpen_path is not None:
                    unpen_summary = self._summarize_path(unpen_path, mode=check_mode)
                    obstacles_avoided_count = max(
                        0,
                        int(unpen_summary["obstacle_exposure_count"])
                        - int(results[check_mode]["obstacle_exposure_count"]),
                    )

        amb = results["ambulatory"]
        wc = results["wheelchair"]
        bike = results["bicycle"]
        amb_m = amb["distance_m"] if amb else None
        wc_m = wc["distance_m"] if wc else None
        if amb_m and wc_m and amb_m > 0:
            detour_ratio = round(wc_m / amb_m, 3)
            detour_extra_m = round(wc_m - amb_m, 2)
        else:
            detour_ratio = None
            detour_extra_m = None

        return {
            "origin_latlon": [float(orig_latlon[0]), float(orig_latlon[1])],
            "dest_latlon": [float(dest_latlon[0]), float(dest_latlon[1])],
            "snap_distance_origin_m": snap_o,
            "snap_distance_dest_m": snap_d,
            "reachable_ambulatory": amb is not None,
            "reachable_wheelchair": wc is not None,
            "reachable_bicycle": bike is not None,
            "ambulatory": amb,
            "wheelchair": wc,
            "bicycle": bike,
            "detour_ratio": detour_ratio,
            "detour_extra_m": detour_extra_m,
            "stairs_avoided": (amb["stairs_traversed"] if amb else 0) - (wc["stairs_traversed"] if wc else 0),
            "avoid_obstacles": bool(avoid_obstacles),
            "obstacles_avoided_count": obstacles_avoided_count,
            "requested_mode": mode_norm,
            "engine": self.engine,
        }


def load_places_index(path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """
    Load the offline Bangkok geocoding places index (`{name, name_th, kind, district, lat, lon}`).

    Falls back cleanly to curated Bangkok landmarks plus the 50 district centroids
    (from scored GeoJSON or dashboard bundle when available, with `experiments/results.csv`).
    """
    p = Path(path) if path is not None else DEFAULT_PLACES_PATH
    if p.is_file():
        try:
            if p.suffix == ".gz":
                with gzip.open(p, "rt", encoding="utf-8") as fh:
                    data = json.load(fh)
            else:
                data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, list) and data:
                return [
                    {
                        "name": str(item.get("name") or ""),
                        "name_th": str(item.get("name_th") or ""),
                        "kind": str(item.get("kind") or "place"),
                        "district": str(item.get("district") or ""),
                        "lat": float(item["lat"]),
                        "lon": float(item["lon"]),
                    }
                    for item in data
                    if "lat" in item and "lon" in item
                ]
        except Exception as exc:
            logger.warning("Failed to read places index %s: %s", p, exc)

    places: List[Dict[str, Any]] = [dict(item) for item in _CORE_BANGKOK_LANDMARKS]
    seen_keys = {(item["kind"], item["name"].lower()) for item in places}

    # Try enriching with real 50-district centroids if scored GeoJSON is present
    scored_gj = PROJECT_ROOT / "data/processed/osm/bangkok/bangkok_districts_accessibility_scored.geojson"
    if scored_gj.is_file():
        try:
            import geopandas as gpd

            gdf = gpd.read_file(scored_gj).to_crs("EPSG:4326")
            for _, row in gdf.iterrows():
                geom = row.geometry
                if geom is None or geom.is_empty:
                    continue
                c = geom.centroid
                name_en = str(row.get("district_name_en") or row.get("name_en") or "").strip()
                name_th = str(row.get("name") or "").strip()
                if name_en and ("district", name_en.lower()) not in seen_keys:
                    places.append({
                        "name": name_en,
                        "name_th": name_th,
                        "kind": "district",
                        "district": name_en,
                        "lat": round(float(c.y), 6),
                        "lon": round(float(c.x), 6),
                    })
                    seen_keys.add(("district", name_en.lower()))
        except Exception as exc:
            logger.warning("Could not load district centroids from GeoJSON: %s", exc)
    else:
        # Still expose district names from experiments/results.csv mapped to landmarks when matched
        results_csv = PROJECT_ROOT / "experiments/results.csv"
        if results_csv.is_file():
            try:
                df = pd.read_csv(results_csv)
                district_coords: Dict[str, Tuple[float, float]] = {}
                for lm in _CORE_BANGKOK_LANDMARKS:
                    district_coords.setdefault(lm["district"], (lm["lat"], lm["lon"]))
                for _, row in df.iterrows():
                    name_en = str(row.get("district_name_en") or "").strip()
                    name_th = str(row.get("name") or "").strip()
                    if not name_en or ("district", name_en.lower()) in seen_keys:
                        continue
                    if name_en in district_coords:
                        lat, lon = district_coords[name_en]
                        places.append({
                            "name": name_en,
                            "name_th": name_th,
                            "kind": "district",
                            "district": name_en,
                            "lat": lat,
                            "lon": lon,
                        })
                        seen_keys.add(("district", name_en.lower()))
            except Exception as exc:
                logger.warning("Could not read experiments/results.csv for fallback places: %s", exc)

    return places


def search_places(places: Sequence[Dict[str, Any]], query: str, limit: int = 10) -> List[Dict[str, Any]]:
    """Literal substring search over places index (safe against regex metacharacters)."""
    q = str(query or "").strip().lower()[:100]
    lim = max(1, min(50, int(limit)))
    if not q:
        return list(places[:lim])

    exact_prefix: List[Dict[str, Any]] = []
    contains: List[Dict[str, Any]] = []
    for item in places:
        n_en = str(item.get("name") or "").lower()
        n_th = str(item.get("name_th") or "").lower()
        dist = str(item.get("district") or "").lower()
        if n_en.startswith(q) or n_th.startswith(q):
            exact_prefix.append(item)
        elif q in n_en or q in n_th or q in dist:
            contains.append(item)
    return (exact_prefix + contains)[:lim]


def count_obstacles_sqlite(db_path: Optional[Path] = None) -> Dict[str, int]:
    """Return total and per-source obstacle counts in the SQLite store (zero if absent)."""
    p = Path(db_path) if db_path is not None else DEFAULT_OBSTACLES_SQLITE_PATH
    if not p.is_file():
        return {"total": 0, "traffy": 0, "cv": 0, "osm": 0}
    try:
        conn = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        try:
            rows = conn.execute("SELECT LOWER(COALESCE(source, 'unknown')), COUNT(*) FROM obstacles GROUP BY LOWER(COALESCE(source, 'unknown'))").fetchall()
            counts = {"total": 0, "traffy": 0, "cv": 0, "osm": 0}
            for src, cnt in rows:
                c = int(cnt)
                counts["total"] += c
                if src in ("traffy", "cv", "osm"):
                    counts[src] += c
            return counts
        finally:
            conn.close()
    except sqlite3.Error:
        return {"total": 0, "traffy": 0, "cv": 0, "osm": 0}


def query_obstacles_sqlite(
    db_path: Optional[Path],
    south: float,
    west: float,
    north: float,
    east: float,
    category: str = "",
    source: str = "all",
    limit: int = 500,
    open_only: bool = False,
) -> List[Dict[str, Any]]:
    """
    Query obstacles within a bounding box from the indexed SQLite schema:
      obstacles(id, source, category, district_name_en, state, timestamp,
                description, photo_url, lat, lon, severity, is_open)
    """
    p = Path(db_path) if db_path is not None else DEFAULT_OBSTACLES_SQLITE_PATH
    if not p.is_file():
        return []

    lim = max(1, min(1000, int(limit)))
    clauses = ["lat >= ? AND lat <= ? AND lon >= ? AND lon <= ?"]
    params: List[Any] = [float(south), float(north), float(west), float(east)]

    traffy_after_sql = (
        "(LOWER(COALESCE(source, '')) = 'cv' AND ("
        "LOWER(COALESCE(id, '')) LIKE '%traffy_after%' OR "
        "LOWER(COALESCE(state, '')) LIKE '%traffy_after%' OR "
        "LOWER(COALESCE(description, '')) LIKE '%traffy_after%' OR "
        "LOWER(COALESCE(photo_url, '')) LIKE '%traffy_after%'"
        "))"
    )
    if open_only:
        clauses.append("is_open = 1")
        clauses.append(f"NOT {traffy_after_sql}")

    cat_norm = str(category or "").strip().lower()
    if cat_norm and cat_norm != "all":
        if cat_norm in ("narrow_width", "narrow_sidewalk"):
            clauses.append("LOWER(category) IN ('narrow_width', 'narrow_sidewalk')")
        else:
            clauses.append("LOWER(category) = ?")
            params.append(cat_norm)

    src_norm = str(source or "all").strip().lower()
    if src_norm and src_norm != "all":
        clauses.append("LOWER(source) = ?")
        params.append(src_norm)

    select_cols = (
        "SELECT id, source, category, district_name_en, state, timestamp, "
        "description, photo_url, lat, lon, severity, is_open FROM obstacles WHERE "
    )
    eff_open_expr = f"(CASE WHEN {traffy_after_sql} THEN 0 ELSE COALESCE(is_open, 0) END)"
    order_tail = f" ORDER BY {eff_open_expr} DESC, severity DESC LIMIT ?"
    base_where = " AND ".join(clauses)

    conn = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    try:
        if (not src_norm or src_norm == "all") and lim >= 10:
            rows: List[Tuple[Any, ...]] = []
            seen_ids: set[str] = set()
            quotas = (("traffy", 0.55), ("osm", 0.25), ("cv", 0.20))
            for q_src, frac in quotas:
                q_lim = max(1, int(round(lim * frac)))
                q_sql = f"{select_cols}{base_where} AND LOWER(source) = ?{order_tail}"
                for row in conn.execute(q_sql, [*params, q_src, q_lim]).fetchall():
                    oid = str(row[0])
                    if oid not in seen_ids:
                        seen_ids.add(oid)
                        rows.append(row)
            if len(rows) < lim:
                fill_sql = f"{select_cols}{base_where}{order_tail}"
                for row in conn.execute(fill_sql, [*params, lim + len(rows)]).fetchall():
                    oid = str(row[0])
                    if oid not in seen_ids:
                        seen_ids.add(oid)
                        rows.append(row)
                        if len(rows) >= lim:
                            break
            rows = rows[:lim]
        else:
            sql = f"{select_cols}{base_where}{order_tail}"
            rows = conn.execute(sql, [*params, lim]).fetchall()
    except sqlite3.Error as exc:
        logger.warning("SQLite obstacle query failed on %s: %s", p, exc)
        return []
    finally:
        conn.close()

    return [_row_to_obstacle_dict(row) for row in rows]


def _round_robin_by_district(
    rows: Sequence[Tuple[Any, ...]],
    target: int,
    seen_ids: set[str],
) -> List[Dict[str, Any]]:
    """Sample up to `target` rows evenly across valid Bangkok districts."""
    if target <= 0 or not rows:
        return []

    by_district: Dict[str, List[Tuple[Any, ...]]] = {}
    fallback_rows: List[Tuple[Any, ...]] = []
    for row in rows:
        oid = str(row[0])
        if oid in seen_ids:
            continue
        dist_clean = _normalize_district_name(row[3])
        if dist_clean:
            by_district.setdefault(dist_clean, []).append(row)
        else:
            fallback_rows.append(row)

    picked: List[Dict[str, Any]] = []
    district_keys = sorted(by_district.keys())
    round_idx = 0
    while len(picked) < target and district_keys:
        next_keys: List[str] = []
        for d_key in district_keys:
            bucket = by_district[d_key]
            if round_idx < len(bucket):
                row = bucket[round_idx]
                oid = str(row[0])
                if oid not in seen_ids:
                    seen_ids.add(oid)
                    picked.append(_row_to_obstacle_dict(row))
                    if len(picked) >= target:
                        break
                if round_idx + 1 < len(bucket):
                    next_keys.append(d_key)
        district_keys = next_keys
        round_idx += 1

    if len(picked) < target and fallback_rows:
        for row in fallback_rows:
            oid = str(row[0])
            if oid in seen_ids:
                continue
            seen_ids.add(oid)
            picked.append(_row_to_obstacle_dict(row))
            if len(picked) >= target:
                break

    return picked


def sample_obstacles_summary(
    sqlite_path: Optional[Path] = None,
    bangkok_layers: Optional[Dict[str, Any]] = None,
    limit: int = 480,
) -> Dict[str, Any]:
    """
    Build a compact balanced real-data obstacle summary payload for static bundle fallback.

    Enforces source quotas matching `/api/obstacles` (55% Traffy split ~78% open / ~22% resolved,
    25% OSM, 20% CV excluding post-resolution `traffy_after` photos from open barriers) with
    round-robin sampling across valid Bangkok districts.
    """
    counts = count_obstacles_sqlite(sqlite_path)
    items: List[Dict[str, Any]] = []
    sqlite_has_osm = counts["osm"] > 0

    p = Path(sqlite_path) if sqlite_path is not None else DEFAULT_OBSTACLES_SQLITE_PATH
    if p.is_file() and counts["total"] > 0:
        max_items = max(1, int(limit))
        target_traffy = max(1, int(round(max_items * 0.55)))
        target_traffy_open = max(1, int(round(target_traffy * 0.78)))
        target_traffy_closed = max(0, target_traffy - target_traffy_open)
        target_osm = max(1, int(round(max_items * 0.25))) if counts["osm"] > 0 else 0
        target_cv = max(0, max_items - target_traffy - target_osm) if counts["cv"] > 0 else 0

        select_base = (
            "SELECT id, source, category, district_name_en, state, timestamp, "
            "description, photo_url, lat, lon, severity, is_open "
            "FROM obstacles WHERE lat >= 13.3 AND lat <= 14.2 AND lon >= 100.1 AND lon <= 101.1 "
        )
        traffy_after_sql = (
            "(LOWER(COALESCE(source, '')) = 'cv' AND ("
            "LOWER(COALESCE(id, '')) LIKE '%traffy_after%' OR "
            "LOWER(COALESCE(state, '')) LIKE '%traffy_after%' OR "
            "LOWER(COALESCE(description, '')) LIKE '%traffy_after%' OR "
            "LOWER(COALESCE(photo_url, '')) LIKE '%traffy_after%'"
            "))"
        )

        traffy_open_rows: List[Tuple[Any, ...]] = []
        traffy_closed_rows: List[Tuple[Any, ...]] = []
        osm_rows: List[Tuple[Any, ...]] = []
        cv_open_rows: List[Tuple[Any, ...]] = []

        conn = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        try:
            traffy_open_rows = conn.execute(
                f"{select_base} AND LOWER(source) = 'traffy' AND is_open = 1 ORDER BY severity DESC"
            ).fetchall()
            traffy_closed_rows = conn.execute(
                f"{select_base} AND LOWER(source) = 'traffy' AND is_open = 0 ORDER BY severity DESC"
            ).fetchall()
            osm_rows = conn.execute(
                f"{select_base} AND LOWER(source) = 'osm' ORDER BY is_open DESC, severity DESC"
            ).fetchall()
            cv_open_rows = conn.execute(
                f"{select_base} AND LOWER(source) = 'cv' AND is_open = 1 AND NOT {traffy_after_sql} ORDER BY severity DESC"
            ).fetchall()
        except sqlite3.Error as exc:
            logger.warning("SQLite obstacle summary query failed on %s: %s", p, exc)
        finally:
            conn.close()

        seen_ids: set[str] = set()
        # Primary balanced per-source quotas
        items.extend(_round_robin_by_district(traffy_open_rows, target_traffy_open, seen_ids))
        items.extend(_round_robin_by_district(traffy_closed_rows, target_traffy_closed, seen_ids))
        items.extend(_round_robin_by_district(osm_rows, target_osm, seen_ids))
        items.extend(_round_robin_by_district(cv_open_rows, target_cv, seen_ids))

        # Backfill cleanly if any bucket had fewer real records than its quota
        if len(items) < max_items:
            for pool in (traffy_open_rows, osm_rows, cv_open_rows, traffy_closed_rows):
                if len(items) >= max_items:
                    break
                items.extend(_round_robin_by_district(pool, max_items - len(items), seen_ids))
        items = items[:max_items]

    # Only fall back to OSM GeoJSON stairs when SQLite does not already supply OSM barriers
    osm_count = 0
    if bangkok_layers and not sqlite_has_osm:
        stairs_gdf = bangkok_layers.get("stairs")
        if stairs_gdf is not None and not stairs_gdf.empty:
            osm_count += len(stairs_gdf)
            remaining = max(0, limit - len(items))
            if remaining > 0:
                sub = stairs_gdf.head(min(remaining, 120))
                try:
                    sub_wgs = sub.to_crs("EPSG:4326")
                except Exception:
                    sub_wgs = sub
                for _, row in sub_wgs.iterrows():
                    geom = row.geometry
                    if geom is None or geom.is_empty:
                        continue
                    c = geom.centroid
                    has_wc_ramp = str(row.get("ramp", "")).lower() == "yes" and str(row.get("wheelchair", "")).lower() == "yes"
                    if has_wc_ramp:
                        continue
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

    return {
        "data_available": bool(counts["total"] > 0 or osm_count > 0),
        "source_counts": {
            "traffy": counts["traffy"],
            "cv": counts["cv"],
            "osm": counts["osm"] + osm_count,
            "total": counts["total"] + osm_count,
        },
        "sample_count": len(items),
        "obstacles": items,
    }
