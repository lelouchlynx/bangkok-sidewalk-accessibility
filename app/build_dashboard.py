"""
Interactive Bangkok-Wide Sidewalk Accessibility Web Application Builder.

Generates a rich, self-contained HTML5/Leaflet/Chart.js analytics application
(`app/bangkok_accessibility_dashboard.html`) embedding real processed data for
all 50 Bangkok districts, walkable sidewalks, verified wheelchair vs. shared
bicycle infrastructure, stair barriers, subdistrict/landmark search (including
Bang Wa, Hua Lamphong, Lumphini, Silom, etc.), and interactive wheelchair
routing comparisons. Uses watermark-free Esri ArcGIS basemaps that require no
API key when opened via `file://` or `http://`.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict

import geopandas as gpd
from shapely import set_precision

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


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


def build_interactive_dashboard_app(
    gdf_scored_districts: gpd.GeoDataFrame,
    bangkok_layers: Dict[str, gpd.GeoDataFrame],
    eval_summary: Dict[str, Any],
    error_audit: Dict[str, Any],
    od_routes_payload: list[Dict[str, Any]],
    output_html_path: Path = Path("app/bangkok_accessibility_dashboard.html"),
) -> Path:
    """Build the standalone interactive Bangkok-wide accessibility analytics web app."""
    output_html_path.parent.mkdir(parents=True, exist_ok=True)

    # 1. Simplify district geometries slightly for responsive browser rendering
    districts_geojson_str = _compact_geojson(gdf_scored_districts, simplify_tol=0.0004)

    # 2. Extract Verified Wheelchair, Bicycle/Shared, and Walkable Footway overlays
    fw = bangkok_layers.get("footways", gpd.GeoDataFrame())
    if not fw.empty and "accessibility_evidence_class" in fw.columns:
        vc_fw = fw[fw["accessibility_evidence_class"] == "verified_wheelchair"][
            ["feature_id", "target_type", "name", "surface", "width_m", "wheelchair", "geometry"]
        ].copy()
        bk_fw = fw[fw["accessibility_evidence_class"] == "bicycle_shared_evidence"][
            ["feature_id", "target_type", "name", "surface", "bicycle", "cycleway", "geometry"]
        ].copy()
    eval_summary_bike_km = float(eval_summary.get("bicycle_shared_evidence_km", 0.0))

    # Extract Walkable Footways for lazy external loading (keeps HTML compact for web/mobile)
    if not fw.empty and "accessibility_evidence_class" in fw.columns:
        wk_fw = fw[fw["accessibility_evidence_class"] == "walkable_unverified"][
            ["target_type", "name", "surface", "geometry"]
        ].copy()

        vc_geojson_str = _compact_geojson(vc_fw, simplify_tol=0.00002)
        bk_geojson_str = _compact_geojson(bk_fw, simplify_tol=0.00004)
        wk_geojson_str = _compact_geojson(wk_fw, simplify_tol=0.00009)
    else:
        vc_geojson_str = '{"type":"FeatureCollection","features":[]}'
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

    # 4. Extract CV Detections & Ground-Truth Field Audit Layer
    cv_gt = bangkok_layers.get("cv_ground_truth")
    if cv_gt is None or cv_gt.empty:
        from src.computer_vision.fusion import generate_cv_ground_truth_geodataframe
        cv_gt = generate_cv_ground_truth_geodataframe()
    cv_gt_geojson_str = _compact_geojson(cv_gt, simplify_tol=0.0)

    summary_json_str = _safe_inline_json_str(json.dumps(eval_summary, ensure_ascii=False, allow_nan=False))
    error_json_str = _safe_inline_json_str(json.dumps(error_audit, ensure_ascii=False, allow_nan=False))
    routes_json_str = _safe_inline_json_str(json.dumps(od_routes_payload, ensure_ascii=False, allow_nan=False))
    districts_geojson_str = _safe_inline_json_str(districts_geojson_str)
    vc_geojson_str = _safe_inline_json_str(vc_geojson_str)
    bk_geojson_str = _safe_inline_json_str(bk_geojson_str)
    st_geojson_str = _safe_inline_json_str(st_geojson_str)
    cv_gt_geojson_str = _safe_inline_json_str(cv_gt_geojson_str)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Bangkok Sidewalk Accessibility — 50-District Platform</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans+Thai:wght@400;500;600&family=IBM+Plex+Sans:wght@400;500;600&display=swap" />
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
  <style>
    :root {{
      --bg-deep: #0f0f10;
      --bg: #141415;
      --surface: #19191b;
      --surface-raised: #232325;
      --hairline: rgba(237, 237, 237, 0.08);
      --hairline-strong: rgba(237, 237, 237, 0.16);
      --text: #ededed;
      --text-secondary: #a1a1a6;
      --muted: #85858b;
      --accent: #2dd4bf;
      --accent-ink: #0f0f10;
      --grade-a: #34d399;
      --grade-b: #2dd4bf;
      --grade-c: #eab308;
      --grade-d: #f97316;
      --danger: #e5484d;
      --bike: #8b5cf6;
      --font-sans: "IBM Plex Sans", "IBM Plex Sans Thai", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      --font-mono: "IBM Plex Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
      --ease: cubic-bezier(0.22, 1, 0.36, 1);
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: var(--font-sans);
      font-size: 13px;
      line-height: 1.45;
      background: var(--bg);
      color: var(--text);
      display: flex;
      flex-direction: column;
      height: 100vh;
      overflow: hidden;
      -webkit-font-smoothing: antialiased;
    }}
    .mono {{
      font-family: var(--font-mono);
      font-variant-numeric: tabular-nums;
    }}
    :focus-visible {{
      outline: 2px solid var(--accent);
      outline-offset: 2px;
    }}
    header {{
      background: var(--bg-deep);
      border-bottom: 1px solid var(--hairline);
      padding: 0 20px;
      height: 56px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 24px;
      flex-shrink: 0;
    }}
    .brand {{
      display: flex;
      align-items: center;
      gap: 12px;
      min-width: 0;
    }}
    .brand-mark {{
      width: 28px;
      height: 28px;
      border-radius: 8px;
      background: var(--surface);
      border: 1px solid var(--hairline-strong);
      display: grid;
      place-items: center;
      color: var(--accent);
      flex-shrink: 0;
    }}
    .brand h1 {{
      font-size: 15px;
      font-weight: 600;
      color: var(--text);
      line-height: 1.2;
      white-space: nowrap;
    }}
    .brand p {{
      font-size: 12px;
      color: var(--muted);
      margin-top: 2px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}
    .kpi-strip {{
      display: flex;
      align-items: center;
      flex-shrink: 0;
    }}
    .kpi {{
      padding: 0 16px;
      border-left: 1px solid var(--hairline);
      display: flex;
      flex-direction: column;
      gap: 2px;
    }}
    .kpi:first-child {{ border-left: none; padding-left: 0; }}
    .kpi:last-child {{ padding-right: 0; }}
    .kpi-label {{
      font-size: 12px;
      font-weight: 400;
      color: var(--muted);
    }}
    .kpi-val {{
      font-family: var(--font-mono);
      font-variant-numeric: tabular-nums;
      font-size: 15px;
      font-weight: 500;
      color: var(--text);
      line-height: 1.2;
    }}
    .kpi-val.is-accent {{ color: var(--accent); }}
    .workspace {{
      display: grid;
      grid-template-columns: 296px 1fr 336px;
      flex: 1;
      min-height: 0;
      overflow: hidden;
    }}
    .sidebar-left, .sidebar-right {{
      background: var(--bg-deep);
      border-right: 1px solid var(--hairline);
      display: flex;
      flex-direction: column;
      min-height: 0;
      overflow-y: auto;
      padding: 12px;
      gap: 12px;
    }}
    .sidebar-right {{
      border-right: none;
      border-left: 1px solid var(--hairline);
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--hairline);
      border-radius: 12px;
      padding: 16px;
      flex-shrink: 0;
    }}
    .card-flex {{
      display: flex;
      flex-direction: column;
      flex: 1;
      min-height: 240px;
      overflow: hidden;
    }}
    .card h2 {{
      font-size: 13px;
      font-weight: 500;
      color: var(--text);
      margin-bottom: 12px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
    }}
    .controls {{ display: flex; gap: 8px; margin-bottom: 8px; }}
    input[type="text"], select {{
      background: var(--bg-deep);
      color: var(--text);
      border: 1px solid var(--hairline-strong);
      border-radius: 8px;
      padding: 8px 12px;
      font-family: var(--font-sans);
      font-size: 12px;
      height: 34px;
      width: 100%;
      transition: border-color 140ms var(--ease);
    }}
    input[type="text"]::placeholder {{ color: var(--muted); }}
    input[type="text"]:focus, select:focus {{
      border-color: var(--accent);
      outline: none;
    }}
    .quick-chips {{
      display: flex;
      gap: 4px;
      flex-wrap: wrap;
      margin-bottom: 12px;
    }}
    .chip {{
      font-family: var(--font-sans);
      font-size: 11px;
      font-weight: 400;
      background: var(--bg-deep);
      color: var(--text-secondary);
      border: 1px solid var(--hairline);
      border-radius: 6px;
      padding: 4px 8px;
      cursor: pointer;
      transition: background-color 140ms var(--ease), border-color 140ms var(--ease), color 140ms var(--ease);
    }}
    .chip:hover {{
      border-color: var(--hairline-strong);
      color: var(--text);
      background: var(--surface-raised);
    }}
    .district-list {{
      flex: 1;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 4px;
      padding-right: 4px;
    }}
    .district-item {{
      background: var(--bg-deep);
      border: 1px solid var(--hairline);
      border-radius: 8px;
      padding: 8px 12px;
      cursor: pointer;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      transition: background-color 140ms var(--ease), border-color 140ms var(--ease);
    }}
    .district-item:hover {{
      border-color: var(--hairline-strong);
      background: var(--surface-raised);
    }}
    .district-item.active {{
      border-color: var(--hairline-strong);
      background: var(--surface-raised);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.10);
    }}
    .d-main {{
      display: flex;
      align-items: flex-start;
      gap: 8px;
      min-width: 0;
    }}
    .d-rank {{
      font-family: var(--font-mono);
      font-variant-numeric: tabular-nums;
      font-size: 11px;
      color: var(--muted);
      width: 24px;
      flex-shrink: 0;
      padding-top: 2px;
    }}
    .d-title {{
      font-size: 13px;
      font-weight: 500;
      color: var(--text);
      line-height: 1.3;
    }}
    .d-sub {{
      font-size: 11px;
      color: var(--muted);
      margin-top: 2px;
    }}
    .d-match {{
      display: inline-block;
      margin-top: 4px;
      font-size: 11px;
      color: var(--accent);
      background: rgba(45, 212, 191, 0.08);
      border: 1px solid rgba(45, 212, 191, 0.24);
      padding: 2px 6px;
      border-radius: 4px;
    }}
    .badge {{
      padding: 4px 8px;
      border-radius: 6px;
      font-family: var(--font-mono);
      font-variant-numeric: tabular-nums;
      font-size: 11px;
      font-weight: 500;
      color: var(--accent-ink);
      flex-shrink: 0;
    }}
    .map-wrapper {{
      position: relative;
      width: 100%;
      height: 100%;
      background: var(--bg);
    }}
    #map {{ width: 100%; height: 100%; background: var(--bg); }}
    .map-hud {{
      position: absolute;
      top: 12px;
      right: 12px;
      z-index: 1000;
      background: rgba(25, 25, 27, 0.96);
      border: 1px solid var(--hairline-strong);
      border-radius: 8px;
      padding: 8px 12px;
      font-size: 12px;
      color: var(--text);
      pointer-events: none;
      box-shadow: 0 4px 16px rgba(0, 0, 0, 0.28);
      max-width: 300px;
    }}
    .map-legend-bar {{
      position: absolute;
      bottom: 20px;
      left: 12px;
      z-index: 1000;
      background: rgba(25, 25, 27, 0.96);
      border: 1px solid var(--hairline-strong);
      border-radius: 8px;
      padding: 8px 12px;
      font-size: 11px;
      color: var(--text-secondary);
      display: flex;
      gap: 12px;
      align-items: center;
      flex-wrap: wrap;
      box-shadow: 0 4px 16px rgba(0, 0, 0, 0.28);
    }}
    .leg-item {{ display: flex; align-items: center; gap: 6px; }}
    .leg-swatch {{ width: 10px; height: 10px; border-radius: 3px; display: inline-block; }}
    .leg-line {{ width: 16px; height: 3px; border-radius: 2px; display: inline-block; }}
    .leg-line-dashed {{
      width: 16px;
      height: 0;
      border-top: 2px dashed var(--text-secondary);
      display: inline-block;
    }}
    .layer-toggles {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
      font-size: 12px;
    }}
    .layer-toggles label {{
      display: flex;
      align-items: center;
      gap: 8px;
      background: var(--bg-deep);
      border: 1px solid var(--hairline);
      padding: 6px 8px;
      border-radius: 8px;
      cursor: pointer;
      user-select: none;
      color: var(--text-secondary);
      transition: border-color 140ms var(--ease), color 140ms var(--ease);
    }}
    .layer-toggles label:hover {{
      border-color: var(--hairline-strong);
      color: var(--text);
    }}
    .layer-toggles input[type="checkbox"] {{
      accent-color: var(--accent);
      flex-shrink: 0;
    }}
    .layer-dot {{
      width: 8px;
      height: 8px;
      border-radius: 50%;
      flex-shrink: 0;
    }}
    .basemap-row {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      margin-bottom: 12px;
      font-size: 12px;
      color: var(--text-secondary);
    }}
    .opacity-row {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      margin-top: 12px;
      font-size: 12px;
      color: var(--muted);
    }}
    .opacity-row input[type="range"] {{ accent-color: var(--accent); }}
    .tab-bar {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 4px;
      background: var(--surface);
      padding: 4px;
      border-radius: 10px;
      border: 1px solid var(--hairline);
      flex-shrink: 0;
    }}
    .tab-btn {{
      background: transparent;
      color: var(--muted);
      border: none;
      padding: 8px;
      border-radius: 6px;
      font-family: var(--font-sans);
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      transition: background-color 140ms var(--ease), color 140ms var(--ease);
    }}
    .tab-btn:hover {{ color: var(--text-secondary); }}
    .tab-btn.active {{
      background: var(--surface-raised);
      color: var(--text);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.08);
    }}
    .tab-pane {{ display: none; flex-direction: column; gap: 12px; }}
    .tab-pane.active {{ display: flex; }}
    .detail-grid {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
      margin-top: 12px;
    }}
    .metric-box {{
      background: var(--bg-deep);
      border: 1px solid var(--hairline);
      padding: 8px 12px;
      border-radius: 8px;
    }}
    .metric-box span {{ display: block; color: var(--muted); font-size: 11px; }}
    .metric-box strong {{
      font-family: var(--font-mono);
      font-variant-numeric: tabular-nums;
      font-size: 13px;
      font-weight: 500;
      color: var(--text);
      margin-top: 2px;
      display: block;
    }}
    .subscore-list {{
      display: flex;
      flex-direction: column;
      gap: 8px;
      margin-top: 8px;
    }}
    .subscore-item {{
      display: flex;
      flex-direction: column;
      gap: 4px;
    }}
    .subscore-head {{
      display: flex;
      justify-content: space-between;
      font-size: 12px;
      color: var(--text-secondary);
    }}
    .subscore-head strong {{
      font-family: var(--font-mono);
      font-variant-numeric: tabular-nums;
      font-weight: 500;
      color: var(--text);
    }}
    .subscore-track {{
      width: 100%;
      height: 6px;
      background: var(--bg-deep);
      border-radius: 4px;
      overflow: hidden;
    }}
    .subscore-fill {{
      width: 100%;
      height: 100%;
      border-radius: 4px;
      transform-origin: left center;
      transition: transform 240ms var(--ease);
    }}
    .guardrail-note {{
      font-size: 12px;
      line-height: 1.5;
      color: var(--text-secondary);
      background: var(--surface-raised);
      border-left: 2px solid var(--hairline-strong);
      padding: 12px;
      border-radius: 8px;
    }}
    .guardrail-note code {{
      font-family: var(--font-mono);
      font-size: 11px;
      color: var(--text);
    }}
    .route-key {{
      display: flex;
      gap: 16px;
      align-items: center;
      margin-top: 8px;
      font-size: 11px;
      color: var(--text-secondary);
    }}
    .route-box {{
      margin-top: 8px;
      background: var(--bg-deep);
      border: 1px solid var(--hairline);
      padding: 12px;
      border-radius: 8px;
      font-size: 12px;
      line-height: 1.55;
      color: var(--text-secondary);
    }}
    .route-box strong {{ color: var(--text); font-weight: 500; }}
    .btn-action, .btn-secondary {{
      border-radius: 8px;
      padding: 0 12px;
      height: 32px;
      font-family: var(--font-sans);
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      transition: background-color 140ms var(--ease), border-color 140ms var(--ease), transform 120ms var(--ease);
    }}
    .btn-action {{
      background: var(--text);
      color: var(--accent-ink);
      border: 1px solid transparent;
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.25);
    }}
    .btn-action:hover {{ background: #dcdce0; }}
    .btn-action:active {{ transform: scale(0.98); }}
    .btn-secondary {{
      background: var(--surface-raised);
      color: var(--text);
      border: 1px solid var(--hairline-strong);
    }}
    .btn-secondary:hover {{ border-color: rgba(237, 237, 237, 0.28); }}
    @media (max-width: 1080px) {{
      body {{ height: auto; overflow: auto; }}
      header {{ height: auto; padding: 12px 16px; flex-wrap: wrap; }}
      .workspace {{ grid-template-columns: 1fr; overflow: visible; }}
      .map-wrapper {{ height: 460px; }}
      .sidebar-left, .sidebar-right {{ border: none; border-bottom: 1px solid var(--hairline); }}
    }}
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <div class="brand-mark" aria-hidden="true">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><polygon points="3 6 9 3 15 6 21 3 21 18 15 21 9 18 3 21"/><line x1="9" y1="3" x2="9" y2="18"/><line x1="15" y1="6" x2="15" y2="21"/></svg>
      </div>
      <div>
        <h1>Bangkok Sidewalk Accessibility</h1>
        <p>50 districts · OpenStreetMap ODbL · Ministerial Regulation B.E. 2548 &amp; 2564</p>
      </div>
    </div>
    <div class="kpi-strip" id="kpiStrip"></div>
  </header>

  <div class="workspace">
    <!-- Left Sidebar: Map Controls, District Explorer, Route Comparison -->
    <div class="sidebar-left">
      <div class="card">
        <h2>Map layers</h2>
        <div class="basemap-row">
          <span>Basemap</span>
          <select id="basemapSelect" style="width: 176px;">
            <option value="esri_street" selected>Esri World Street</option>
            <option value="esri_dark">Esri Dark Gray</option>
            <option value="esri_light">Esri Light Gray</option>
            <option value="esri_sat">Esri Satellite</option>
          </select>
        </div>
        <div class="layer-toggles">
          <label><input type="checkbox" id="toggleDistricts" checked /><span class="layer-dot" style="background:var(--grade-b);"></span>Districts</label>
          <label><input type="checkbox" id="toggleWalkable" /><span class="layer-dot" style="background:#06b6d4;"></span>Walkable</label>
          <label><input type="checkbox" id="toggleVerifiedWC" checked /><span class="layer-dot" style="background:var(--accent);"></span>Verified WC</label>
          <label><input type="checkbox" id="toggleCvGt" checked /><span class="layer-dot" style="background:#f59e0b;"></span>Field audits</label>
          <label><input type="checkbox" id="toggleBikeShared" checked /><span class="layer-dot" style="background:var(--bike);"></span>Bike / shared</label>
          <label><input type="checkbox" id="toggleStairs" /><span class="layer-dot" style="background:var(--danger);"></span>Stair barriers</label>
          <label><input type="checkbox" id="toggleRoutes" checked /><span class="layer-dot" style="background:var(--text-secondary);"></span>Routes</label>
        </div>
        <div class="opacity-row">
          <span>District fill opacity <b id="opacityValLabel" class="mono">22%</b></span>
          <input type="range" id="districtOpacitySlider" min="0" max="70" value="22" style="width: 120px;" />
        </div>
      </div>

      <div class="card card-flex">
        <h2>Districts <span id="districtCountLabel" class="mono" style="color:var(--accent);">50/50</span></h2>
        <div class="controls">
          <input type="text" id="searchDistrict" placeholder="Search district or hub" />
          <select id="filterGrade" style="width: 112px;">
            <option value="ALL">All grades</option>
            <option value="A">Grade A (&ge;75)</option>
            <option value="B">Grade B (60–74)</option>
            <option value="C">Grade C (45–59)</option>
            <option value="D">Grade D (&lt;45)</option>
          </select>
        </div>
        <div class="quick-chips" id="quickChips">
          <button type="button" class="chip" data-search="Yaowaphanit" title="Audit spotlight: Thanon Yaowaphanit">Yaowaphanit</button>
          <button type="button" class="chip" data-search="Song Wat" title="Audit spotlight: Thanon Song Wat">Song Wat</button>
          <button type="button" class="chip" data-search="Bang Wa">Bang Wa</button>
          <button type="button" class="chip" data-search="Hua Lamphong">Hua Lamphong</button>
          <button type="button" class="chip" data-search="Lumphini">Lumphini</button>
          <button type="button" class="chip" data-search="Silom">Silom</button>
          <button type="button" class="chip" data-search="">Reset</button>
        </div>
        <div class="district-list" id="districtList"></div>
      </div>

      <div class="card">
        <h2>Route comparison</h2>
        <select id="routeSelect"></select>
        <div style="display:flex;gap:8px;margin-top:8px;align-items:center;">
          <button class="btn-action" id="btnPickRouteMode" type="button" style="flex:1;">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="22" y1="12" x2="18" y2="12"/><line x1="6" y1="12" x2="2" y2="12"/><line x1="12" y1="6" x2="12" y2="2"/><line x1="12" y1="22" x2="12" y2="18"/></svg>
            <span>Pick points (A &rarr; B)</span>
          </button>
          <button class="btn-secondary" id="btnClearCustomRoute" type="button">Reset</button>
        </div>
        <div class="route-key">
          <span class="leg-item"><span class="leg-line-dashed"></span>Ambulatory</span>
          <span class="leg-item"><span class="leg-line" style="background:var(--accent);"></span>Wheelchair</span>
        </div>
        <div id="customRouteHint" style="font-size:11px;color:var(--muted);margin-top:8px;">Live routing uses <code>/api/route</code> via <code>app/server.py</code></div>
        <div class="route-box" id="routeSummaryBox"></div>
      </div>
    </div>

    <!-- Center: Interactive Leaflet Map -->
    <div class="map-wrapper">
      <div id="map"></div>
      <div class="map-hud" id="mapHud">
        <div style="font-weight:500;">Bangkok 50-district network</div>
        <div style="color:var(--muted);font-size:11px;">Hover or click any district or corridor</div>
      </div>
      <div class="map-legend-bar">
        <div class="leg-item"><span class="leg-swatch" style="background:var(--grade-a);"></span>Grade A (&ge;75)</div>
        <div class="leg-item"><span class="leg-swatch" style="background:var(--grade-b);"></span>Grade B (60–74)</div>
        <div class="leg-item"><span class="leg-swatch" style="background:var(--grade-c);"></span>Grade C (45–59)</div>
        <div class="leg-item"><span class="leg-swatch" style="background:var(--grade-d);"></span>Grade D (&lt;45)</div>
        <div class="leg-item"><span class="leg-line" style="background:#06b6d4;"></span>Walkable</div>
        <div class="leg-item"><span class="leg-line" style="background:var(--accent);"></span>Verified WC</div>
        <div class="leg-item"><span class="leg-line" style="background:var(--bike);"></span>Bike / shared</div>
        <div class="leg-item"><span class="leg-line" style="background:var(--danger);"></span>Stairs</div>
      </div>
    </div>

    <!-- Right Sidebar: Tabbed Inspector & Audit -->
    <div class="sidebar-right">
      <div class="tab-bar" id="rightTabBar">
        <button type="button" class="tab-btn active" id="tabBtnInspector" data-tab="inspector">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/></svg>
          <span>District inspector</span>
        </button>
        <button type="button" class="tab-btn" id="tabBtnAudit" data-tab="audit">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>
          <span>Citywide audit</span>
        </button>
      </div>

      <div class="tab-pane active" id="tabPaneInspector">
        <div class="card" id="selectedDistrictCard">
          <h2>
            <span id="selTitle">Select a district</span>
            <button type="button" class="btn-secondary" id="btnZoomDistrict" title="Zoom map to this district">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/><line x1="11" y1="8" x2="11" y2="14"/><line x1="8" y1="11" x2="14" y2="11"/></svg>
              <span>Zoom</span>
            </button>
          </h2>
          <div id="selSubtitle" style="font-size: 12px; color: var(--muted);">Click any district on the map or list</div>
          <div id="selHubsRow" style="margin-top: 4px; font-size: 12px; color: var(--accent);"></div>

          <div class="detail-grid" id="selMetricsGrid"></div>

          <h2 style="margin-top: 16px; margin-bottom: 4px;">Sub-score breakdown (0–100)</h2>
          <div class="subscore-list" id="selSubscoreBars"></div>
        </div>

        <div class="card">
          <h2>Field observation</h2>
          <div class="guardrail-note">
            <strong>Curb ramps and shared corridors:</strong> Along Bang Wa (Phasi Charoen), Tha Phra, and Hua Lamphong, curb cuts and shared paths allow continuous wheeled passage, while overpass stairs (<code>highway=steps</code>) require at-grade crossing detours.
          </div>
        </div>
      </div>

      <div class="tab-pane" id="tabPaneAudit">
        <div class="card">
          <h2>Wheelchair vs. bicycle evidence</h2>
          <div class="guardrail-note">
            <strong>Methodological guardrail:</strong> Bicycle lanes and cycleways (<code>bicycle=yes</code>, <code>cycleway=*</code>) are scored separately in Bicycle Mobility (<strong>{eval_summary_bike_km:,.2f} km</strong>) and excluded from Wheelchair Accessibility (<strong>{eval_summary['verified_wheelchair_km']:,.2f} km</strong> verified) and dedicated cycleway wheelchair routing. Missing OSM tags remain <code>unknown</code>.
          </div>
          <div style="height: 176px; margin-top: 12px;">
            <canvas id="evidenceChart"></canvas>
          </div>
        </div>

        <div class="card">
          <h2>OSM missingness audit (%)</h2>
          <div style="font-size: 12px; color: var(--muted); margin-bottom: 8px;">
            Share of mapped Bangkok features missing explicit OSM accessibility tags
          </div>
          <div style="height: 200px;">
            <canvas id="missingnessChart"></canvas>
          </div>
        </div>
      </div>
    </div>
  </div>

  <script>
    const DISTRICTS_GEOJSON = {districts_geojson_str};
    window.__WALKABLE_FW_DATA = window.__WALKABLE_FW_DATA || null;
    const VERIFIED_WC_GEOJSON = {vc_geojson_str};
    const BIKE_SHARED_GEOJSON = {bk_geojson_str};
    const STAIRS_GEOJSON = {st_geojson_str};
    const EVAL_SUMMARY = {summary_json_str};
    const ERROR_AUDIT = {error_json_str};
    const OD_ROUTES = {routes_json_str};
    const CV_GT_GEOJSON = {cv_gt_geojson_str};

    // Subdistricts (Khwaeng), BTS/MRT Stations, and Neighborhood Lookup Index across Bangkok
    const DISTRICT_HUBS_INDEX = {{
      "Phasi Charoen": {{
        keywords: ["bang wa", "บางหว้า", "bts bang wa", "mrt bang wa", "phetkasem", "เพชรเกษม", "bang phai", "บางไผ่", "phae charoen", "seacon bangkae", "siam university", "khlong bang luang"],
        label: "Bang Wa (บางหว้า) • BTS/MRT Bang Wa Hub • Phetkasem Corridor",
        focusLatLon: [13.7208, 100.4578]
      }},
      "Pathum Wan": {{
        keywords: ["lumphini", "ลุมพินี", "hua lamphong", "หัวลำโพง", "siam", "สยาม", "chidlom", "ชิดลม", "phloen chit", "เพลินจิต", "sam yan", "สามย่าน", "ratchadamri", "ราชดำริ", "mbk", "chulalongkorn", "witthayu", "wireless road"],
        label: "Lumphini (ลุมพินี) • Hua Lamphong • Siam • Sam Yan • Chidlom",
        focusLatLon: [13.7330, 100.5340]
      }},
      "Pom Prap Sattru Phai": {{
        keywords: ["hua lamphong", "หัวลำโพง", "klong thom", "คลองถม", "golden mount", "ภูเขาทอง", "wat saket", "bobae", "โบ๊เบ๊", "charoen krung"],
        label: "Hua Lamphong Border • Golden Mount • Charoen Krung",
        focusLatLon: [13.7440, 100.5130]
      }},
      "Bang Rak": {{
        keywords: ["silom", "สีลม", "sala daeng", "ศาลาแดง", "sam yan", "si phraya", "สี่พระยา", "surawong", "สุรวงศ์", "bang rak", "บางรัก", "chong nonsi", "sapha taksin", "charoen krung"],
        label: "Silom (สีลม) • Sala Daeng • Si Phraya • Saphan Taksin",
        focusLatLon: [13.7265, 100.5260]
      }},
      "Sathon": {{
        keywords: ["sathorn", "sathon", "สาทร", "chong nonsi", "ช่องนนทรี", "saint louis", "เซนต์หลุยส์", "suan phlu", "สวนพลู", "thung maha mek", "krung thon buri"],
        label: "Sathorn (สาทร) • Chong Nonsi • Suan Phlu",
        focusLatLon: [13.7190, 100.5340]
      }},
      "Thon Buri": {{
        keywords: ["wongwian yai", "วงเวียนใหญ่", "talat phlu", "ตลาดพลู", "pho nimit", "โพธิ์นิมิตร", "bukkhalo", "ดาวคะนอง", "dao khanong", "intha raphithak", "bang yi ruea"],
        label: "Wongwian Yai (วงเวียนใหญ่) • Talat Phlu • Pho Nimit",
        focusLatLon: [13.7222, 100.4932]
      }},
      "Bangkok Yai": {{
        keywords: ["tha phra", "ท่าพระ", "wat arun", "วัดอรุณ", "itsarahap", "อิสรภาพ", "charan sanitwong", "จรัญสนิทวงศ์", "wang doem"],
        label: "Tha Phra (ท่าพระ) • Wat Arun • Itsaraphap",
        focusLatLon: [13.7295, 100.4742]
      }},
      "Khlong San": {{
        keywords: ["iconsiam", "ไอคอนสยาม", "krung thon buri", "กรุงธนบุรี", "charoen nakhon", "เจริญนคร", "khlong san", "คลองสาน", "wongwian yai"],
        label: "Krung Thon Buri • Charoen Nakhon • IconSiam",
        focusLatLon: [13.7260, 100.5060]
      }},
      "Phra Nakhon": {{
        keywords: ["grand palace", "สนามหลวง", "sanam luang", "khao san", "ข้าวสาร", "pak khlong talat", "ปากคลองตลาด", "wang burapha", "sam yot", "สามยอด", "ratchadamnoen", "monument"],
        label: "Sanam Luang • Khao San • Sam Yot • Pak Khlong Talat",
        focusLatLon: [13.7563, 100.4980]
      }},
      "Samphanthawong": {{
        keywords: ["yaowarat", "เยาวราช", "yaowaphanit", "เยาวพานิชย์", "song wat", "ทรงวาด", "chinatown", "wat mangkon", "วัดมังกร", "sampheng", "สำเพ็ง", "talat noi", "ตลาดน้อย", "hua lamphong"],
        label: "Yaowarat (Chinatown) • Yaowaphanit (เยาวพานิชย์) • Song Wat (ทรงวาด) • Talat Noi",
        focusLatLon: [13.7388, 100.5082]
      }},
      "Khlong Toei": {{
        keywords: ["sukhumvit", "สุขุมวิท", "asok", "อโศก", "nana", "นานา", "phrom phong", "พร้อมพงษ์", "queen sirikit", "คลองเตย", "rama iv", "พระราม 4", "ekkamai", "เอกมัย", "phra khanong"],
        label: "Asok • Phrom Phong • Queen Sirikit • Rama IV",
        focusLatLon: [13.7230, 100.5600]
      }},
      "Watthana": {{
        keywords: ["sukhumvit", "สุขุมวิท", "asok", "อโศก", "thong lo", "ทองหล่อ", "ekkamai", "เอกมัย", "phrom phong", "พร้อมพงษ์", "nana", "นานา", "on nut", "pridi"],
        label: "Sukhumvit • Thong Lo (ทองหล่อ) • Ekkamai • Asok",
        focusLatLon: [13.7360, 100.5750]
      }},
      "Ratchathewi": {{
        keywords: ["victory monument", "อนุสาวรีย์ชัย", "pratunam", "ประตูน้ำ", "phaya thai", "พญาไท", "ratchathewi", "ราชเทวี", "makkasan", "มักกะสัน", "ratchaprarop"],
        label: "Victory Monument (อนุสาวรีย์ชัยฯ) • Phaya Thai • Pratunam",
        focusLatLon: [13.7580, 100.5345]
      }},
      "Phaya Thai": {{
        keywords: ["ari", "อารีย์", "sanam pao", "สนามเป้า", "saphan khwai", "สะพานควาย", "phahonyothin", "พหลโยธิน"],
        label: "Ari (อารีย์) • Sanam Pao • Saphan Khwai",
        focusLatLon: [13.7795, 100.5446]
      }},
      "Chatuchak": {{
        keywords: ["mo chit", "หมอชิต", "chatuchak", "จตุจักร", "lat phrao", "ลาดพร้าว", "kasetsart", "เกษตรศาสตร์", "bang sue", "บางซื่อ", "ratchayothin"],
        label: "Mo Chit (หมอชิต) • Chatuchak Park • Ha Yaek Lat Phrao",
        focusLatLon: [13.8025, 100.5538]
      }},
      "Bang Sue": {{
        keywords: ["krung thep aphiwat", "กรุงเทพอภิวัฒน์", "bang sue", "บางซื่อ", "tao poon", "เตาปูน", "bang son", "บางซ่อน", "wong sawang"],
        label: "Krung Thep Aphiwat Central Terminal • Tao Poon • Bang Sue",
        focusLatLon: [13.8060, 100.5310]
      }},
      "Huai Khwang": {{
        keywords: ["rama 9", "พระราม 9", "ratchada", "รัชดา", "huai khwang", "ห้วยขวาง", "sutthisan", "สุทธิสาร", "phetchaburi", "เพชรบุรี"],
        label: "Rama IX (พระราม 9) • Ratchadaphisek • Huai Khwang",
        focusLatLon: [13.7740, 100.5740]
      }},
      "Din Daeng": {{
        keywords: ["din daeng", "ดินแดง", "ratchada", "รัชดา", "cultural centre", "ศูนย์วัฒนธรรม", "vibhavadi"],
        label: "Thailand Cultural Centre • Ratchada • Din Daeng",
        focusLatLon: [13.7650, 100.5620]
      }},
      "Bang Khae": {{
        keywords: ["bang khae", "บางแค", "lak song", "หลักสอง", "the mall bangkhae", "phetkasem", "เพชรเกษม", "phasi charoen"],
        label: "Bang Khae (บางแค) • MRT Lak Song • Phetkasem West",
        focusLatLon: [13.7130, 100.4080]
      }},
      "Chom Thong": {{
        keywords: ["wutthakat", "วุฒากาศ", "chom thong", "จอมทอง", "rama 2", "พระราม 2", "bang mod", "บางมด", "dao khanong"],
        label: "BTS Wutthakat (วุฒากาศ) • Bang Mod • Rama II",
        focusLatLon: [13.6940, 100.4640]
      }},
      "Bang Na": {{
        keywords: ["bang na", "บางนา", "bearing", "แบริ่ง", "udom suk", "อุดมสุข", "bitect", "ไบเทค", "central bangna"],
        label: "Bang Na (บางนา) • Udom Suk • BITEC • Bearing",
        focusLatLon: [13.6680, 100.6048]
      }},
      "Phra Khanong": {{
        keywords: ["on nut", "อ่อนนุช", "bang chak", "บางจาก", "punnawithi", "ปุณณวิถี", "sukhumvit 77"],
        label: "On Nut (อ่อนนุช) • Bang Chak • Punnawithi",
        focusLatLon: [13.6990, 100.6010]
      }},
      "Bang Phlat": {{
        keywords: ["pin klao", "ปิ่นเกล้า", "bang yi khan", "บางยี่ขัน", "sirindhorn", "สิรินธร", "bang phlat", "บางพลัด"],
        label: "Pin Klao (ปิ่นเกล้า) • Sirindhorn • Bang Yi Khan",
        focusLatLon: [13.7780, 100.4860]
      }},
      "Bangkok Noi": {{
        keywords: ["siriraj", "ศิริราช", "thonburi station", "ไฟฉาย", "fai chai", "bang khun non", "บางขุนนนท์", "wang lang", "วังหลัง"],
        label: "Siriraj Hospital (ศิริราช) • Bang Khun Non • Fai Chai",
        focusLatLon: [13.7580, 100.4720]
      }},
      "Don Mueang": {{
        keywords: ["don mueang", "ดอนเมือง", "airport", "สนามบินดอนเมือง", "song prapha", "สรงประภา", "vibhavadi"],
        label: "Don Mueang Airport (ดอนเมือง) • SRT Red Line",
        focusLatLon: [13.9180, 100.5950]
      }},
      "Lat Krabang": {{
        keywords: ["lat krabang", "ลาดกระบัง", "suvarnabhumi", "สุวรรณภูมิ", "airport rail link", "kmitl", "พระจอมเกล้า"],
        label: "Lat Krabang (ลาดกระบัง) • Airport Rail Link • KMITL",
        focusLatLon: [13.7280, 100.7480]
      }}
    }};

    function esc(val) {{
      return String(val ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
    }}

    function scoreColor(score) {{
      if (score >= 75) return "#34d399";
      if (score >= 60) return "#2dd4bf";
      if (score >= 45) return "#eab308";
      if (score >= 30) return "#f97316";
      return "#e5484d";
    }}

    // Populate top KPI Strip (4 concise figures)
    const kpis = [
      ["Districts", EVAL_SUMMARY.districts_evaluated + " / 50", false],
      ["Footways", EVAL_SUMMARY.total_footway_length_km.toLocaleString() + " km", false],
      ["Verified WC", EVAL_SUMMARY.verified_wheelchair_km.toLocaleString() + " km", false],
      ["Mean score", EVAL_SUMMARY.mean_accessibility_score + " / 100", true]
    ];
    document.getElementById("kpiStrip").innerHTML = kpis.map(
      ([label, val, isAcc]) => `<div class="kpi"><div class="kpi-label">${{label}}</div><div class="kpi-val${{isAcc ? " is-accent" : ""}}">${{val}}</div></div>`
    ).join("");

    // Initialize Leaflet Map with Canvas Renderer for 60fps performance
    const map = L.map("map", {{
      center: [13.742, 100.520],
      zoom: 12,
      preferCanvas: true
    }});

    // Watermark-Free Esri ArcGIS Online Basemaps (No API Key Required on file:// or http://)
    const basemaps = {{
      esri_street: L.layerGroup([
        L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{{z}}/{{y}}/{{x}}", {{
          attribution: "Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ, TomTom, Esri Thailand",
          maxZoom: 19
        }})
      ]),
      esri_dark: L.layerGroup([
        L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{{z}}/{{y}}/{{x}}", {{
          attribution: "Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ",
          maxZoom: 16
        }}),
        L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{{z}}/{{y}}/{{x}}", {{
          maxZoom: 16
        }})
      ]),
      esri_light: L.layerGroup([
        L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{{z}}/{{y}}/{{x}}", {{
          attribution: "Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ",
          maxZoom: 16
        }}),
        L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Reference/MapServer/tile/{{z}}/{{y}}/{{x}}", {{
          maxZoom: 16
        }})
      ]),
      esri_sat: L.layerGroup([
        L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}", {{
          attribution: "Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics",
          maxZoom: 19
        }})
      ])
    }};

    let currentBasemap = basemaps.esri_street;
    currentBasemap.addTo(map);

    document.getElementById("basemapSelect").addEventListener("change", (e) => {{
      map.removeLayer(currentBasemap);
      currentBasemap = basemaps[e.target.value] || basemaps.esri_street;
      currentBasemap.addTo(map);
    }});

    const districtLayerGroup = L.layerGroup().addTo(map);
    const walkableLayerGroup = L.layerGroup();
    let walkableRendered = false;
    let walkableLoading = false;

    function initWalkableLayer(geojsonData) {{
      if (walkableRendered || !geojsonData) return;
      L.geoJSON(geojsonData, {{
        style: {{ color: "#0891b2", weight: 2.0, opacity: 0.72 }},
        onEachFeature: (f, l) => l.bindTooltip(
          `<b>Walkable Sidewalk / Footway</b>: ${{esc(f.properties.name || "Unnamed")}} (${{esc(f.properties.target_type)}}, surface=${{esc(f.properties.surface)}})`
        )
      }}).addTo(walkableLayerGroup);
      walkableRendered = true;
    }}

    function ensureWalkableLayerLoaded() {{
      if (walkableRendered) {{
        map.addLayer(walkableLayerGroup);
        return;
      }}
      if (window.__WALKABLE_FW_DATA) {{
        initWalkableLayer(window.__WALKABLE_FW_DATA);
        map.addLayer(walkableLayerGroup);
        return;
      }}
      if (walkableLoading) return;
      walkableLoading = true;
      const hudEl = document.getElementById("mapHud");
      if (hudEl) hudEl.textContent = "Loading walkable footways layer";
      const s = document.createElement("script");
      s.src = "data/walkable_footways.js";
      s.onload = () => {{
        walkableLoading = false;
        if (window.__WALKABLE_FW_DATA) {{
          initWalkableLayer(window.__WALKABLE_FW_DATA);
          map.addLayer(walkableLayerGroup);
          if (hudEl) hudEl.textContent = "Walkable footways layer loaded";
        }}
      }};
      s.onerror = () => {{
        walkableLoading = false;
        const msg = window.location.protocol === "file:"
          ? "Walkable footways blocked under file:// — run python app/server.py --port 8080"
          : "Could not load data/walkable_footways.js";
        if (hudEl) hudEl.innerHTML = `<span style="color:#eab308;font-weight:500;">${{msg}}</span>`;
      }};
      document.head.appendChild(s);
    }}
    const bikeSharedLayerGroup = L.layerGroup().addTo(map);
    const verifiedWCLayerGroup = L.layerGroup().addTo(map);
    const cvGtLayerGroup = L.layerGroup().addTo(map);
    const stairsLayerGroup = L.layerGroup();
    const routesLayerGroup = L.layerGroup().addTo(map);

    const districtFeatureMap = {{}};
    let selectedDistrictName = null;
    let userFillOpacity = 0.22;

    function getEffectiveDistrictFillOpacity() {{
      const z = map.getZoom();
      if (z >= 15) return Math.min(userFillOpacity, 0.05);
      if (z >= 13) return Math.min(userFillOpacity, 0.12);
      return userFillOpacity;
    }}

    const mapHud = document.getElementById("mapHud");

    const geojsonDistricts = L.geoJSON(DISTRICTS_GEOJSON, {{
      style: (feat) => ({{
        fillColor: scoreColor(feat.properties.accessibility_score),
        color: "#0f0f10",
        weight: 1.25,
        fillOpacity: getEffectiveDistrictFillOpacity()
      }}),
      onEachFeature: (feat, layer) => {{
        const p = feat.properties;
        districtFeatureMap[p.district_name_en] = {{ feat, layer }};
        layer.on("mouseover", () => {{
          layer.setStyle({{ weight: 2.2, color: "#2dd4bf" }});
          mapHud.innerHTML = `
            <div class="mono" style="font-weight:500;color:var(--accent);">#${{esc(p.accessibility_rank)}} ${{esc(p.district_name_en)}} (${{esc(p.name)}})</div>
            <div class="mono" style="margin-top:2px;">Score ${{esc(p.accessibility_score)}} / 100 · ${{esc(p.accessibility_grade)}}</div>
            <div style="color:var(--muted);font-size:11px;margin-top:2px;">Footways ${{esc(p.footway_length_km)}} km · Bike ${{esc(p.bicycle_shared_km)}} km</div>
          `;
        }});
        layer.on("mouseout", () => {{
          const isSel = selectedDistrictName === p.district_name_en;
          layer.setStyle({{
            weight: isSel ? 2.4 : 1.25,
            color: isSel ? "#2dd4bf" : "#0f0f10",
            fillOpacity: getEffectiveDistrictFillOpacity()
          }});
        }});
        layer.on("click", () => selectDistrict(p.district_name_en, false));
      }}
    }}).addTo(districtLayerGroup);

    // Automatically adjust polygon fill opacity on zoom so street details stay clear
    map.on("zoomend", () => {{
      const eff = getEffectiveDistrictFillOpacity();
      geojsonDistricts.eachLayer(l => l.setStyle({{ fillOpacity: eff }}));
    }});

    document.getElementById("districtOpacitySlider").addEventListener("input", (e) => {{
      userFillOpacity = parseInt(e.target.value, 10) / 100.0;
      document.getElementById("opacityValLabel").textContent = e.target.value + "%";
      const eff = getEffectiveDistrictFillOpacity();
      geojsonDistricts.eachLayer(l => l.setStyle({{ fillOpacity: eff }}));
    }});

    // Walkable Sidewalks & Footways Layer loaded lazily on toggle via data/walkable_footways.js

    // Bicycle / Shared Evidence Layer
    L.geoJSON(BIKE_SHARED_GEOJSON, {{
      style: {{ color: "#8b5cf6", weight: 3.0, opacity: 0.88 }},
      onEachFeature: (f, l) => l.bindTooltip(
        `<b>Bicycle / shared (unverified WC)</b>: ${{esc(f.properties.name || "Shared path")}} (bicycle=${{esc(f.properties.bicycle)}})`
      )
    }}).addTo(bikeSharedLayerGroup);

    // Verified Wheelchair Layer
    L.geoJSON(VERIFIED_WC_GEOJSON, {{
      style: {{ color: "#14b8a6", weight: 4.0, opacity: 0.96 }},
      onEachFeature: (f, l) => l.bindTooltip(
        `<b>Verified wheelchair corridor</b>: ${{esc(f.properties.name || "Accessible path")}} (wheelchair=${{esc(f.properties.wheelchair)}}, width=${{esc(f.properties.width_m || "N/A")}}m)`
      )
    }}).addTo(verifiedWCLayerGroup);

    // Stair Barriers Layer
    L.geoJSON(STAIRS_GEOJSON, {{
      style: {{ color: "#e5484d", weight: 3.6, opacity: 0.92 }},
      onEachFeature: (f, l) => l.bindTooltip(
        `<b>Stair barrier (highway=steps)</b>: ${{esc(f.properties.name || "Steps")}} (steps=${{esc(f.properties.step_count)}}, ramp=${{esc(f.properties.ramp)}}, ramp:bicycle=${{esc(f.properties.ramp_bicycle)}})`
      )
    }}).addTo(stairsLayerGroup);

    // Ground-Truth Field Audits Layer
    L.geoJSON(CV_GT_GEOJSON, {{
      pointToLayer: (feature, latlng) => {{
        const isAudit = feature.properties.layer_type === "ground_truth_audit";
        return L.circleMarker(latlng, {{
          radius: isAudit ? 7 : 5,
          fillColor: isAudit ? "#f59e0b" : "#2dd4bf",
          color: "#ffffff",
          weight: 2,
          opacity: 1.0,
          fillOpacity: 0.95
        }});
      }},
      style: (feature) => {{
        const isAudit = feature.properties.layer_type === "ground_truth_audit";
        return {{
          color: isAudit ? "#f59e0b" : "#2dd4bf",
          weight: 4.5,
          opacity: 0.95
        }};
      }},
      onEachFeature: (f, l) => {{
        const p = f.properties;
        const label = p.layer_type === "ground_truth_audit" ? "Field audit" : "CV detection";
        l.bindTooltip(`
          <b>${{label}}</b>: ${{esc(p.name || "")}}<br/>
          <span>Status: <b>${{esc(p.accessibility_status || "verified")}}</b> · Width: <b>${{p.width_m ? esc(p.width_m) + "m" : "N/A"}}</b> · Kerb: <b>${{esc(p.kerb || "flush/lowered")}}</b></span><br/>
          <span style="font-size:11px;color:#a1a1a6;">${{esc(p.notes || "")}}</span>
        `);
      }}
    }}).addTo(cvGtLayerGroup);

    // Layer checkbox toggles
    document.getElementById("toggleDistricts").addEventListener("change", e => e.target.checked ? map.addLayer(districtLayerGroup) : map.removeLayer(districtLayerGroup));
    document.getElementById("toggleWalkable").addEventListener("change", e => {{
      if (e.target.checked) {{
        ensureWalkableLayerLoaded();
      }} else {{
        map.removeLayer(walkableLayerGroup);
      }}
    }});
    document.getElementById("toggleVerifiedWC").addEventListener("change", e => e.target.checked ? map.addLayer(verifiedWCLayerGroup) : map.removeLayer(verifiedWCLayerGroup));
    document.getElementById("toggleCvGt").addEventListener("change", e => e.target.checked ? map.addLayer(cvGtLayerGroup) : map.removeLayer(cvGtLayerGroup));
    document.getElementById("toggleBikeShared").addEventListener("change", e => e.target.checked ? map.addLayer(bikeSharedLayerGroup) : map.removeLayer(bikeSharedLayerGroup));
    document.getElementById("toggleStairs").addEventListener("change", e => e.target.checked ? map.addLayer(stairsLayerGroup) : map.removeLayer(stairsLayerGroup));
    document.getElementById("toggleRoutes").addEventListener("change", e => e.target.checked ? map.addLayer(routesLayerGroup) : map.removeLayer(routesLayerGroup));

    // Right Sidebar Tab Switcher
    function switchRightTab(tab) {{
      document.getElementById("tabBtnInspector").classList.toggle("active", tab === "inspector");
      document.getElementById("tabBtnAudit").classList.toggle("active", tab === "audit");
      document.getElementById("tabPaneInspector").classList.toggle("active", tab === "inspector");
      document.getElementById("tabPaneAudit").classList.toggle("active", tab === "audit");
    }}

    document.getElementById("rightTabBar").addEventListener("click", (e) => {{
      const btn = e.target.closest(".tab-btn[data-tab]");
      if (btn) switchRightTab(btn.dataset.tab);
    }});

    function updateDistrictInspector(p) {{
      document.getElementById("selTitle").innerHTML = `<span class="mono">#${{esc(p.accessibility_rank)}}</span> ${{esc(p.district_name_en)}} <span class="badge" style="background:${{scoreColor(p.accessibility_score)}};margin-left:4px;">WC ${{esc(p.accessibility_score)}}</span>`;
      document.getElementById("selSubtitle").textContent = `${{p.name}} · ${{p.district_quadrant || "n/a"}} · Bike ${{p.bicycle_mobility_score ?? "n/a"}} (#${{p.bicycle_mobility_rank ?? "?"}}/50)`;

      const hubInfo = DISTRICT_HUBS_INDEX[p.district_name_en];
      document.getElementById("selHubsRow").textContent = hubInfo ? `Hubs: ${{hubInfo.label}}` : "";

      const items = [
        ["Data confidence", p.data_confidence_score + " / 100"],
        ["Footways", `${{p.footway_length_km}} km (${{p.footway_segments}})`],
        ["Verified wheelchair", `${{p.verified_wheelchair_km}} km (${{p.verified_wheelchair_segments}})`],
        ["Bicycle / shared", `${{p.bicycle_shared_km}} km (${{p.bicycle_shared_segments}})`],
        ["Crossings", `${{p.crossing_count}} (${{p.signalized_crossings}} sig)`],
        ["Stair barriers", `${{p.stair_segments}} (${{p.unramped_barrier_stairs}} unramped)`],
        ["Sidewalk confirmed", `${{p.road_sidewalk_yes}} / ${{p.road_segments}} (${{(p.road_sidewalk_yes_ratio*100).toFixed(1)}}%)`],
        ["Sidewalk unknown", `${{p.road_sidewalk_unknown}} (${{(p.road_sidewalk_unknown_ratio*100).toFixed(1)}}%)`]
      ];
      document.getElementById("selMetricsGrid").innerHTML = items.map(
        ([k, v]) => `<div class="metric-box"><span>${{esc(k)}}</span><strong>${{esc(v)}}</strong></div>`
      ).join("");

      const subscores = [
        ["Sidewalk coverage (15%)", p.subscore_coverage, "#71717a"],
        ["Network continuity (25%)", p.subscore_continuity, "#71717a"],
        ["Crossing safety (20%)", p.subscore_crossings, "#71717a"],
        ["Barrier-free index (20%)", p.subscore_barrier_free, "#71717a"],
        ["Verified wheelchair (20%)", p.subscore_verified_wheelchair ?? 0, "#2dd4bf"]
      ];
      document.getElementById("selSubscoreBars").innerHTML = subscores.map(([label, val, col]) => {{
        const ratio = Math.min(1, Math.max(0, Number(val) / 100));
        return `
        <div class="subscore-item">
          <div class="subscore-head"><span>${{label}}</span><strong>${{Number(val).toFixed(1)}} / 100</strong></div>
          <div class="subscore-track"><div class="subscore-fill" style="transform:scaleX(${{ratio.toFixed(4)}});background:${{col}};"></div></div>
        </div>`;
      }}).join("");
    }}

    function selectDistrict(nameEn, panMap = false, customLatLon = null) {{
      selectedDistrictName = nameEn;
      document.querySelectorAll(".district-item").forEach(el => {{
        el.classList.toggle("active", el.dataset.name === nameEn);
      }});
      const entry = districtFeatureMap[nameEn];
      if (!entry) return;
      switchRightTab("inspector");
      updateDistrictInspector(entry.feat.properties);

      geojsonDistricts.eachLayer(l => {{
        const isSel = l === entry.layer;
        l.setStyle({{
          weight: isSel ? 2.4 : 1.25,
          color: isSel ? "#2dd4bf" : "#0f0f10",
          fillOpacity: getEffectiveDistrictFillOpacity()
        }});
      }});

      if (panMap) {{
        if (customLatLon) {{
          map.setView(customLatLon, 15);
        }} else {{
          map.fitBounds(entry.layer.getBounds(), {{ maxZoom: 14 }});
        }}
      }}
    }}

    document.getElementById("btnZoomDistrict").addEventListener("click", () => {{
      if (selectedDistrictName && districtFeatureMap[selectedDistrictName]) {{
        map.fitBounds(districtFeatureMap[selectedDistrictName].layer.getBounds(), {{ maxZoom: 14 }});
      }}
    }});

    function getHubMatchForDistrict(nameEn, q) {{
      if (!q) return null;
      const info = DISTRICT_HUBS_INDEX[nameEn];
      if (!info) return null;
      const hit = info.keywords.find(kw => kw.toLowerCase().includes(q) || q.includes(kw.toLowerCase()));
      return hit ? info : null;
    }}

    function renderDistrictList() {{
      const q = document.getElementById("searchDistrict").value.trim().toLowerCase();
      const g = document.getElementById("filterGrade").value;
      const listEl = document.getElementById("districtList");

      const filtered = DISTRICTS_GEOJSON.features.filter(f => {{
        const p = f.properties;
        const directMatch = p.district_name_en.toLowerCase().includes(q) || p.name.toLowerCase().includes(q);
        const hubMatch = getHubMatchForDistrict(p.district_name_en, q);
        const matchText = !q || directMatch || Boolean(hubMatch);
        const matchGrade = g === "ALL" || (g === "D" ? (p.accessibility_grade.startsWith("D") || p.accessibility_grade.startsWith("E")) : p.accessibility_grade.startsWith(g));
        return matchText && matchGrade;
      }});

      document.getElementById("districtCountLabel").textContent = `${{filtered.length}}/50`;

      if (filtered.length === 0) {{
        listEl.innerHTML = `
          <div style="padding:16px;text-align:center;color:var(--muted);font-size:12px;background:var(--bg-deep);border-radius:8px;border:1px solid var(--hairline);">
            No district matched "<b>${{esc(q)}}</b>"<br/>
            <span style="font-size:11px;">Try Bang Wa, Phasi Charoen, Hua Lamphong, Lumphini, or Silom</span>
          </div>
        `;
        return;
      }}

      listEl.innerHTML = filtered.map(f => {{
        const p = f.properties;
        const hubMatch = getHubMatchForDistrict(p.district_name_en, q);
        const focusAttr = hubMatch && hubMatch.focusLatLon ? esc(JSON.stringify(hubMatch.focusLatLon)) : "";
        const isActive = selectedDistrictName === p.district_name_en ? "active" : "";
        return `<div class="district-item ${{isActive}}" tabindex="0" data-name="${{esc(p.district_name_en)}}" data-focus="${{focusAttr}}">
          <div class="d-main">
            <span class="d-rank">#${{esc(p.accessibility_rank)}}</span>
            <div>
              <div class="d-title">${{esc(p.district_name_en)}}</div>
              <div class="d-sub">${{esc(p.name)}} · <span class="mono">${{esc(p.footway_length_km)}} km</span></div>
              ${{hubMatch ? `<span class="d-match">${{esc(hubMatch.label)}}</span>` : ""}}
            </div>
          </div>
          <span class="badge" style="background:${{scoreColor(p.accessibility_score)}}">${{esc(p.accessibility_score)}}</span>
        </div>`;
      }}).join("");
    }}

    document.getElementById("districtList").addEventListener("click", (e) => {{
      const item = e.target.closest(".district-item");
      if (!item) return;
      const focusVal = item.dataset.focus ? JSON.parse(item.dataset.focus) : null;
      selectDistrict(item.dataset.name, true, focusVal);
    }});

    document.getElementById("districtList").addEventListener("keydown", (e) => {{
      if (e.key !== "Enter" && e.key !== " ") return;
      const item = e.target.closest(".district-item");
      if (!item) return;
      e.preventDefault();
      const focusVal = item.dataset.focus ? JSON.parse(item.dataset.focus) : null;
      selectDistrict(item.dataset.name, true, focusVal);
    }});

    document.getElementById("quickChips").addEventListener("click", (e) => {{
      const chip = e.target.closest(".chip[data-search]");
      if (chip) quickSearch(chip.dataset.search);
    }});

    function quickSearch(term) {{
      const input = document.getElementById("searchDistrict");
      input.value = term;
      renderDistrictList();
      if (term) {{
        // Automatically select and pan to the first matched district/hub
        const q = term.toLowerCase();
        for (const f of DISTRICTS_GEOJSON.features) {{
          const nameEn = f.properties.district_name_en;
          const hubMatch = getHubMatchForDistrict(nameEn, q);
          if (nameEn.toLowerCase().includes(q) || hubMatch) {{
            selectDistrict(nameEn, true, hubMatch ? hubMatch.focusLatLon : null);
            break;
          }}
        }}
      }} else {{
        map.setView([13.742, 100.520], 12);
      }}
    }}

    document.getElementById("searchDistrict").addEventListener("input", renderDistrictList);
    document.getElementById("filterGrade").addEventListener("change", renderDistrictList);
    renderDistrictList();

    // Populate OD Route Selector
    // Live Click-to-Route Anywhere (A -> B via /api/route when served with app/server.py)
    const customRouteLayer = L.layerGroup().addTo(map);
    let pickMode = false;
    let pickPoints = [];
    const pickBtn = document.getElementById("btnPickRouteMode");
    const clearPickBtn = document.getElementById("btnClearCustomRoute");
    const pickHintEl = document.getElementById("customRouteHint");
    if (window.location.protocol === "file:" && pickHintEl) {{
      pickHintEl.innerHTML = "<span style='color:#eab308;'>Static <code>file://</code> preview — run <code>python app/server.py --port 8080</code> for walkable layer and live routing</span>";
    }}

    function resetCustomRoute() {{
      pickPoints = [];
      pickMode = false;
      customRouteLayer.clearLayers();
      if (pickBtn) pickBtn.querySelector("span").textContent = "Pick points (A → B)";
      if (pickHintEl) pickHintEl.innerHTML = "Live routing uses <code>/api/route</code> via <code>app/server.py</code>";
    }}

    if (pickBtn) {{
      pickBtn.addEventListener("click", () => {{
        if (window.location.protocol === "file:") {{
          if (pickHintEl) pickHintEl.innerHTML = "<span style='color:#eab308;'>Offline <code>file://</code> mode — run <code>python app/server.py</code> and open <code>http://127.0.0.1:8080/</code></span>";
          return;
        }}
        pickPoints = [];
        pickMode = true;
        customRouteLayer.clearLayers();
        pickBtn.querySelector("span").textContent = "Click origin (A) on map";
        if (pickHintEl) pickHintEl.textContent = "Step 1/2: Click anywhere on the map to set origin (A)";
      }});
    }}
    if (clearPickBtn) clearPickBtn.addEventListener("click", resetCustomRoute);

    map.on("click", async (ev) => {{
      if (!pickMode) return;
      const lat = ev.latlng.lat.toFixed(6);
      const lon = ev.latlng.lng.toFixed(6);
      pickPoints.push([parseFloat(lat), parseFloat(lon)]);
      L.circleMarker([parseFloat(lat), parseFloat(lon)], {{
        radius: 6, color: "#fff", weight: 2,
        fillColor: pickPoints.length === 1 ? "#34d399" : "#e5484d", fillOpacity: 0.95
      }}).bindTooltip(pickPoints.length === 1 ? "Origin (A)" : "Destination (B)").addTo(customRouteLayer);

      if (pickPoints.length === 1) {{
        if (pickBtn) pickBtn.querySelector("span").textContent = "Click destination (B)";
        if (pickHintEl) pickHintEl.textContent = `Origin (${{lat}}, ${{lon}}) · Step 2/2: Click destination (B)`;
        return;
      }}
      pickMode = false;
      if (pickBtn) pickBtn.querySelector("span").textContent = "Computing route";
      const [o, d] = pickPoints;
      const box = document.getElementById("routeSummaryBox");
      if (box) box.innerHTML = "Querying <code>/api/route</code> across citywide graph";
      try {{
        const resp = await fetch(`/api/route?orig=${{o[0]}},${{o[1]}}&dest=${{d[0]}},${{d[1]}}`);
        const r = await resp.json();
        if (!resp.ok) throw new Error(r.error || "API error");
        if (r.ambulatory && r.ambulatory.coords_segments) {{
          r.ambulatory.coords_segments.forEach(seg => L.polyline(seg, {{ color: "#a1a1a6", weight: 4, dashArray: "6,6", opacity: 0.88 }}).addTo(customRouteLayer));
        }}
        if (r.wheelchair && r.wheelchair.coords_segments) {{
          r.wheelchair.coords_segments.forEach(seg => L.polyline(seg, {{ color: "#2dd4bf", weight: 5, opacity: 0.96 }}).addTo(customRouteLayer));
        }}
        const ambReachable = Boolean(r.reachable_ambulatory ?? (r.ambulatory && r.ambulatory.reachable));
        const wcReachable = Boolean(r.reachable_wheelchair ?? (r.wheelchair && r.wheelchair.reachable));
        const ambDist = ambReachable && r.ambulatory ? `${{r.ambulatory.distance_m}} m (stairs: ${{r.ambulatory.stairs_traversed ?? 0}})` : "Unreachable";
        const wcDist = wcReachable && r.wheelchair ? `${{r.wheelchair.distance_m}} m` : "Blocked / disconnected";
        const detour = wcReachable && r.detour_ratio ? `${{r.detour_ratio}}x (+${{r.detour_extra_m ?? 0}}m)` : "N/A";
        const snapA = r.snap_distance_origin_m ?? r.origin_snap_m ?? "?";
        const snapB = r.snap_distance_dest_m ?? r.dest_snap_m ?? "?";
        if (box) {{
          box.innerHTML = `
            <div><strong>Custom route (A &rarr; B)</strong></div>
            <div>Ambulatory <span class="mono"><strong>${{esc(ambDist)}}</strong></span></div>
            <div>Wheelchair <span class="mono"><strong style="color:var(--accent);">${{esc(wcDist)}}</strong> (${{esc(detour)}})</span></div>
            <div>Stairs avoided <span class="mono"><strong>${{esc(r.stairs_avoided ?? 0)}}</strong></span></div>
            <div class="mono" style="font-size:11px;color:var(--muted);">Snap A ${{esc(snapA)}}m · Snap B ${{esc(snapB)}}m</div>
          `;
        }}
        if (pickHintEl) pickHintEl.textContent = "Route computed · click Pick points to try another pair";
      }} catch (err) {{
        if (box) box.innerHTML = `<span style="color:#e5484d;">Route failed: ${{esc(err.message)}}</span>`;
      }} finally {{
        if (pickBtn) pickBtn.querySelector("span").textContent = "Pick points (A → B)";
      }}
    }});

    const routeSelect = document.getElementById("routeSelect");
    routeSelect.innerHTML = OD_ROUTES.map((r, idx) => `<option value="${{idx}}">${{esc(r.od_id)}}: ${{esc(r.name)}}</option>`).join("");

    function renderSelectedRoute(idx, panToRoute = false) {{
      routesLayerGroup.clearLayers();
      const r = OD_ROUTES[idx];
      if (!r) return;
      const amb = r.ambulatory;
      const wc = r.wheelchair;
      const latlngs = [];

      if (amb && amb.coords_segments) {{
        amb.coords_segments.forEach(seg => {{
          L.polyline(seg, {{ color: "#a1a1a6", weight: 3.5, dashArray: "6,6", opacity: 0.9 }})
            .bindTooltip(`Ambulatory: ${{amb.distance_m}}m (stairs: ${{amb.stairs_traversed}})`)
            .addTo(routesLayerGroup);
          seg.forEach(pt => latlngs.push(pt));
        }});
      }}
      if (wc && wc.coords_segments) {{
        wc.coords_segments.forEach(seg => {{
          L.polyline(seg, {{ color: "#2dd4bf", weight: 5.0, opacity: 0.96 }})
            .bindTooltip(`Wheelchair barrier-free: ${{wc.distance_m}}m (0 unramped stairs)`)
            .addTo(routesLayerGroup);
          seg.forEach(pt => latlngs.push(pt));
        }});
      }}

      if (r.origin_latlon) {{
        L.circleMarker(r.origin_latlon, {{ radius: 6, color: "#34d399", fillColor: "#34d399", fillOpacity: 1 }})
          .bindTooltip("Origin: " + esc(r.name.split("->")[0])).addTo(routesLayerGroup);
      }}
      if (r.dest_latlon) {{
        L.circleMarker(r.dest_latlon, {{ radius: 6, color: "#e5484d", fillColor: "#e5484d", fillOpacity: 1 }})
          .bindTooltip("Destination: " + esc(r.name.split("->")[1] || "")).addTo(routesLayerGroup);
      }}

      document.getElementById("routeSummaryBox").innerHTML = `
        <div>Ambulatory <span class="mono"><strong>${{amb ? amb.distance_m + " m" : "N/A"}}</strong> (${{amb ? amb.stairs_traversed : 0}} stairs)</span></div>
        <div>Wheelchair <span class="mono"><strong style="color:var(--accent);">${{wc ? wc.distance_m + " m" : "Unreachable"}}</strong> (${{r.detour_ratio ? r.detour_ratio + "x, +" + r.detour_extra_m + "m" : "1.0x"}})</span></div>
        <div>Stairs avoided <span class="mono"><strong>${{r.stairs_avoided || 0}}</strong></span></div>
      `;

      if (panToRoute && latlngs.length > 0) {{
        map.fitBounds(L.latLngBounds(latlngs), {{ padding: [40, 40], maxZoom: 16 }});
      }}
    }}

    routeSelect.addEventListener("change", e => {{
      renderSelectedRoute(parseInt(e.target.value, 10), true);
    }});
    if (OD_ROUTES.length > 0) renderSelectedRoute(0, false);

    // Select #1 District initially
    if (DISTRICTS_GEOJSON.features.length > 0) {{
      selectDistrict(DISTRICTS_GEOJSON.features[0].properties.district_name_en, false);
    }}

    // Evidence & Missingness global charts (in Tab 2)
    new Chart(document.getElementById("evidenceChart").getContext("2d"), {{
      type: "doughnut",
      data: {{
        labels: ["Verified wheelchair (km)", "Bicycle / shared (km)", "Walkable unverified (km)"],
        datasets: [{{
          data: [
            EVAL_SUMMARY.verified_wheelchair_km,
            EVAL_SUMMARY.bicycle_shared_evidence_km,
            Math.max(0, +(EVAL_SUMMARY.total_footway_length_km - EVAL_SUMMARY.verified_wheelchair_km - EVAL_SUMMARY.bicycle_shared_evidence_km).toFixed(2))
          ],
          backgroundColor: ["#2dd4bf", "#71717a", "#27272a"],
          borderColor: "#19191b",
          borderWidth: 2
        }}]
      }},
      options: {{
        responsive: true,
        maintainAspectRatio: false,
        plugins: {{
          legend: {{
            position: "right",
            labels: {{ color: "#a1a1a6", font: {{ family: "IBM Plex Mono", size: 11 }}, boxWidth: 10 }}
          }}
        }}
      }}
    }});

    const miss = ERROR_AUDIT.attribute_missingness_pct || {{}};
    new Chart(document.getElementById("missingnessChart").getContext("2d"), {{
      type: "bar",
      data: {{
        labels: ["Width", "Kerb", "Tactile", "Wheelchair", "Stair ramp", "Surface", "Road sidewalk"],
        datasets: [{{
          label: "% Unknown in OSM",
          data: [
            miss.footway_width_unknown_pct,
            miss.crossing_kerb_unknown_pct,
            miss.crossing_tactile_unknown_pct,
            miss.footway_wheelchair_unknown_pct,
            miss.stairs_ramp_unknown_pct,
            miss.footway_surface_unknown_pct,
            miss.road_sidewalk_unknown_pct
          ],
          backgroundColor: ["#2dd4bf", "#71717a", "#71717a", "#71717a", "#71717a", "#71717a", "#52525b"],
          borderRadius: 4
        }}]
      }},
      options: {{
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        scales: {{
          x: {{
            min: 0,
            max: 100,
            grid: {{ color: "rgba(237, 237, 237, 0.06)" }},
            ticks: {{ color: "#85858b", font: {{ family: "IBM Plex Mono", size: 11 }} }}
          }},
          y: {{
            grid: {{ display: false }},
            ticks: {{ color: "#a1a1a6", font: {{ family: "IBM Plex Mono", size: 11 }} }}
          }}
        }},
        plugins: {{ legend: {{ display: false }} }}
      }}
    }});
  </script>
</body>
</html>
"""
    walkable_js_path = output_html_path.parent / "data" / "walkable_footways.js"
    walkable_js_path.parent.mkdir(parents=True, exist_ok=True)
    walkable_js_path.write_text(f"window.__WALKABLE_FW_DATA = {wk_geojson_str};\n", encoding="utf-8")
    logger.info("Exported lazy walkable vector bundle: %s", walkable_js_path)

    output_html_path.write_text(html, encoding="utf-8")
    logger.info("Built interactive Bangkok 50-district analytics app at %s (%d bytes)", output_html_path, output_html_path.stat().st_size)
    return output_html_path
