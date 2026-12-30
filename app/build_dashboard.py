"""
Bangkok Sidewalk Accessibility Explorer Builder.

Assembles modular frontend source files (`app/web/index.html`,
`app/web/styles.css`, `app/web/app.js`) into a standalone interactive HTML5
and Leaflet 1.9.4 application (`app/bangkok_accessibility_dashboard.html`)
plus lazy-loaded vector layers (`app/data/walkable_footways.js` and
`app/data/obstacles_summary.js`).
"""

from __future__ import annotations

import json
import logging
import re
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import geopandas as gpd
from shapely import set_precision

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

WEB_DIR = Path(__file__).resolve().parent / "web"
_TOKEN_RE = re.compile(r"__[A-Z0-9_]+__")
_DATA_LICENSE_HEADER = (
    "// Data: © OpenStreetMap contributors (ODbL 1.0) | BMA Traffy Fondue | "
    "Mapillary/KartaView/Panoramax (CC-BY-SA-4.0)\n"
)


def _safe_inline_json_str(raw_json: str) -> str:
    """Escape characters that could break out of an HTML <script> block."""
    return (
        raw_json.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _compact_geojson(gdf: gpd.GeoDataFrame, simplify_tol: float = 0.00005) -> str:
    """Return a compact, coordinate-rounded GeoJSON string for fast browser rendering."""
    if gdf.empty:
        return '{"type":"FeatureCollection","features":[]}'
    sub = gdf.to_crs("EPSG:4326").copy()
    if simplify_tol > 0:
        sub["geometry"] = sub["geometry"].simplify(simplify_tol, preserve_topology=True)
    try:
        sub["geometry"] = set_precision(sub["geometry"].values, grid_size=0.00001)
    except Exception:
        pass
    return sub.to_json(drop_id=True)


def _read_optional_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {"data": data}
    except Exception as exc:
        logger.warning("Failed to read optional JSON %s: %s", path, exc)
        return None


def build_interactive_dashboard_app(
    gdf_scored_districts: gpd.GeoDataFrame,
    bangkok_layers: Dict[str, gpd.GeoDataFrame],
    eval_summary: Dict[str, Any],
    error_audit: Dict[str, Any],
    od_routes_payload: list[Dict[str, Any]],
    output_html_path: Path = Path("app/bangkok_accessibility_dashboard.html"),
    validation_metrics: Optional[Dict[str, Any]] = None,
    cv_metrics: Optional[Dict[str, Any]] = None,
    traffy_summary: Optional[Dict[str, Any]] = None,
    obstacles_meta: Optional[Dict[str, Any]] = None,
) -> Path:
    """Build the standalone interactive Bangkok-wide accessibility analytics web app."""
    from src.network.multimodal_router import DEFAULT_OBSTACLES_SQLITE_PATH, sample_obstacles_summary

    output_html_path.parent.mkdir(parents=True, exist_ok=True)

    # 1. District choropleth polygons
    districts_geojson_str = _compact_geojson(gdf_scored_districts, simplify_tol=0.0004)

    # 2. Extract Verified Wheelchair, Narrow/Inaccessible Barriers, Bicycle/Shared, and Unverified Footpath overlays
    fw = bangkok_layers.get("footways", gpd.GeoDataFrame())
    if not fw.empty and "accessibility_evidence_class" in fw.columns:
        vc_cols = [c for c in ["feature_id", "target_type", "name", "surface", "width_m", "width_status", "wheelchair", "wheelchair_evidence_source", "traffy_open_count", "geometry"] if c in fw.columns]
        vc_fw = fw[fw["accessibility_evidence_class"] == "verified_wheelchair"][vc_cols].copy()
        inacc_cols = [c for c in ["feature_id", "target_type", "name", "surface", "width_m", "width_status", "wheelchair", "wheelchair_evidence_source", "traffy_open_count", "geometry"] if c in fw.columns]
        inacc_fw = fw[fw["accessibility_evidence_class"] == "inaccessible"][inacc_cols].copy()
        bk_cols = [c for c in ["feature_id", "target_type", "name", "surface", "width_m", "width_status", "bicycle", "cycleway", "geometry"] if c in fw.columns]
        bk_fw = fw[fw["accessibility_evidence_class"] == "bicycle_shared_evidence"][bk_cols].copy()
        wk_cols = [c for c in ["target_type", "name", "surface", "geometry"] if c in fw.columns]
        wk_fw = fw[fw["accessibility_evidence_class"] == "walkable_unverified"][wk_cols].copy()

        vc_geojson_str = _compact_geojson(vc_fw, simplify_tol=0.00002)
        narrow_geojson_str = _compact_geojson(inacc_fw, simplify_tol=0.00003)
        bk_geojson_str = _compact_geojson(bk_fw, simplify_tol=0.00004)
        wk_geojson_str = _compact_geojson(wk_fw, simplify_tol=0.00009)
    else:
        vc_geojson_str = '{"type":"FeatureCollection","features":[]}'
        narrow_geojson_str = '{"type":"FeatureCollection","features":[]}'
        bk_geojson_str = '{"type":"FeatureCollection","features":[]}'
        wk_geojson_str = '{"type":"FeatureCollection","features":[]}'

    # 3. Extract Stair Barriers
    st = bangkok_layers.get("stairs", gpd.GeoDataFrame())
    if not st.empty:
        st_sub = st[
            ["feature_id", "name", "step_count", "handrail", "ramp", "ramp_bicycle", "wheelchair", "geometry"]
        ].copy()
        st_geojson_str = _compact_geojson(st_sub, simplify_tol=0.00003)
    else:
        st_geojson_str = '{"type":"FeatureCollection","features":[]}'

    # 4. Extract Field Audit & CV Ground-Truth Layer
    cv_gt = bangkok_layers.get("cv_ground_truth")
    if cv_gt is None or cv_gt.empty:
        from src.computer_vision.fusion import generate_cv_ground_truth_geodataframe

        cv_gt = generate_cv_ground_truth_geodataframe()
    cv_gt_geojson_str = _compact_geojson(cv_gt, simplify_tol=0.0)

    # 5. Export compact real obstacles summary for instant map load / static fallback
    obs_summary = sample_obstacles_summary(
        sqlite_path=DEFAULT_OBSTACLES_SQLITE_PATH,
        bangkok_layers=bangkok_layers,
        limit=400,
    )
    obs_meta_payload = obstacles_meta if obstacles_meta is not None else {
        "data_available": obs_summary["data_available"],
        "source_counts": obs_summary["source_counts"],
        "sample_count": obs_summary["sample_count"],
    }

    data_dir = output_html_path.parent / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    obstacles_js_path = data_dir / "obstacles_summary.js"
    obstacles_js_path.write_text(
        f"{_DATA_LICENSE_HEADER}window.__OBSTACLES_SUMMARY = {json.dumps(obs_summary, ensure_ascii=False, allow_nan=False)};\n",
        encoding="utf-8",
    )
    logger.info("Exported compact obstacles summary bundle: %s", obstacles_js_path)

    # 6. Load modular web assets and assemble via single-pass token injection
    template_html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    css_bundle = (WEB_DIR / "styles.css").read_text(encoding="utf-8")
    js_bundle = (WEB_DIR / "app.js").read_text(encoding="utf-8")

    replacements = {
        "__CSS_BUNDLE__": css_bundle,
        "__JS_BUNDLE__": js_bundle,
        "__DISTRICTS_GEOJSON__": _safe_inline_json_str(districts_geojson_str),
        "__VERIFIED_WC_GEOJSON__": _safe_inline_json_str(vc_geojson_str),
        "__NARROW_BARRIERS_GEOJSON__": _safe_inline_json_str(narrow_geojson_str),
        "__BIKE_SHARED_GEOJSON__": _safe_inline_json_str(bk_geojson_str),
        "__STAIRS_GEOJSON__": _safe_inline_json_str(st_geojson_str),
        "__CV_GT_GEOJSON__": _safe_inline_json_str(cv_gt_geojson_str),
        "__EVAL_SUMMARY__": _safe_inline_json_str(json.dumps(eval_summary, ensure_ascii=False, allow_nan=False)),
        "__ERROR_AUDIT__": _safe_inline_json_str(json.dumps(error_audit, ensure_ascii=False, allow_nan=False)),
        "__OD_ROUTES__": _safe_inline_json_str(json.dumps(od_routes_payload, ensure_ascii=False, allow_nan=False)),
        "__VALIDATION_METRICS__": _safe_inline_json_str(json.dumps(validation_metrics, ensure_ascii=False, allow_nan=False)),
        "__CV_METRICS__": _safe_inline_json_str(json.dumps(cv_metrics, ensure_ascii=False, allow_nan=False)),
        "__TRAFFY_SUMMARY__": _safe_inline_json_str(json.dumps(traffy_summary, ensure_ascii=False, allow_nan=False)),
        "__OBSTACLES_META__": _safe_inline_json_str(json.dumps(obs_meta_payload, ensure_ascii=False, allow_nan=False)),
    }

    html = _TOKEN_RE.sub(lambda m: replacements.get(m.group(0), m.group(0)), template_html)

    walkable_js_path = data_dir / "walkable_footways.js"
    walkable_js_path.write_text(
        f"{_DATA_LICENSE_HEADER}window.__WALKABLE_FW_DATA = {wk_geojson_str};\n",
        encoding="utf-8",
    )
    logger.info("Exported lazy walkable vector bundle: %s", walkable_js_path)

    output_html_path.write_text(html, encoding="utf-8")
    logger.info(
        "Built interactive Bangkok 50-district analytics app at %s (%d bytes)",
        output_html_path,
        output_html_path.stat().st_size,
    )
    return output_html_path


def _load_cached_inputs_and_build() -> Path:
    """Load cached processed GeoJSONs and experiment outputs to rebuild the dashboard."""
    from src.network.build_graph import build_pedestrian_graph
    from src.network.routing import (
        BENCHMARK_OD_PAIRS,
        CITYWIDE_CORRIDOR_OD_PAIRS,
        compute_accessible_route,
    )

    proc_osm = PROJECT_ROOT / "data/processed/osm"
    proc_bkk = proc_osm / "bangkok"
    exp_dir = PROJECT_ROOT / "experiments"

    logger.info("Loading cached 50-district scores and overlay layers...")
    gdf_scored = gpd.read_file(proc_bkk / "bangkok_districts_accessibility_scored.geojson")
    results_csv = exp_dir / "results.csv"
    if results_csv.is_file():
        import pandas as pd

        res_df = pd.read_csv(results_csv)
        if "district_name_en" in res_df.columns and "district_name_en" in gdf_scored.columns:
            res_idx = res_df.drop_duplicates(subset=["district_name_en"]).set_index("district_name_en")
            for col in res_idx.columns:
                if col == "geometry":
                    continue
                gdf_scored[col] = gdf_scored["district_name_en"].map(res_idx[col])
            logger.info("Synced %d district metric columns from %s in memory (GeoJSON untouched).", len(res_idx.columns), results_csv)
    bangkok_layers: Dict[str, gpd.GeoDataFrame] = {
        "footways": gpd.read_file(proc_bkk / "bangkok_footways.geojson"),
        "stairs": gpd.read_file(proc_bkk / "bangkok_stairs.geojson"),
    }
    cv_path = proc_bkk / "bangkok_cv_ground_truth.geojson"
    if cv_path.exists():
        bangkok_layers["cv_ground_truth"] = gpd.read_file(cv_path)

    eval_summary = json.loads((exp_dir / "bangkok_evaluation_summary.json").read_text(encoding="utf-8"))
    error_audit = json.loads((exp_dir / "bangkok_error_audit.json").read_text(encoding="utf-8"))
    validation_metrics = _read_optional_json(exp_dir / "bangkok_validation_metrics.json")
    cv_metrics = _read_optional_json(exp_dir / "cv_training_metrics.json")
    traffy_summary = _read_optional_json(exp_dir / "traffy_summary.json")

    logger.info("Computing benchmark OD routes from cached pedestrian networks...")
    lumphini_net = gpd.read_file(proc_osm / "lumphini_pedestrian_network_combined.geojson")
    bangkok_net = gpd.read_file(proc_bkk / "bangkok_pedestrian_network_combined.geojson")

    G_lumphini = build_pedestrian_graph(lumphini_net, snap_tolerance_m=2.0)
    G_bangkok = build_pedestrian_graph(bangkok_net, snap_tolerance_m=2.5)

    od_routes_payload: list[Dict[str, Any]] = []
    for item in BENCHMARK_OD_PAIRS:
        route = compute_accessible_route(
            G_lumphini, item["origin_latlon"], item["dest_latlon"], include_bicycle=True
        )
        route["od_id"] = item["od_id"]
        route["name"] = item["name"]
        od_routes_payload.append(route)

    for item in CITYWIDE_CORRIDOR_OD_PAIRS:
        route = compute_accessible_route(
            G_bangkok, item["origin_latlon"], item["dest_latlon"], include_bicycle=True
        )
        route["od_id"] = item["od_id"]
        route["name"] = item["name"]
        od_routes_payload.append(route)

    return build_interactive_dashboard_app(
        gdf_scored_districts=gdf_scored,
        bangkok_layers=bangkok_layers,
        eval_summary=eval_summary,
        error_audit=error_audit,
        od_routes_payload=od_routes_payload,
        output_html_path=PROJECT_ROOT / "app/bangkok_accessibility_dashboard.html",
        validation_metrics=validation_metrics,
        cv_metrics=cv_metrics,
        traffy_summary=traffy_summary,
    )


if __name__ == "__main__":
    _load_cached_inputs_and_build()