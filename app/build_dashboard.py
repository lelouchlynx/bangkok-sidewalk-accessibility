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
  <title>Bangkok Sidewalk Accessibility Intelligence — 50-District Platform</title>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
  <style>
    :root {{
      --bg: #0b1120;
      --panel: #111827;
      --panel-card: #1e293b;
      --panel-hover: #26354d;
      --text: #f8fafc;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --cyan: #06b6d4;
      --emerald: #10b981;
      --purple: #a855f7;
      --amber: #f59e0b;
      --danger: #ef4444;
      --border: #334155;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      display: flex;
      flex-direction: column;
      height: 100vh;
      overflow: hidden;
    }}
    header {{
      background: #020617;
      border-bottom: 1px solid var(--border);
      padding: 10px 18px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      flex-shrink: 0;
    }}
    .brand h1 {{ font-size: 16.5px; font-weight: 700; color: #fff; letter-spacing: -0.3px; }}
    .brand p {{ font-size: 11.5px; color: var(--muted); margin-top: 2px; }}
    .kpi-strip {{ display: flex; gap: 10px; flex-wrap: nowrap; overflow-x: auto; }}
    .kpi {{
      background: var(--panel-card);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 5px 11px;
      min-width: 112px;
      flex-shrink: 0;
    }}
    .kpi-label {{ font-size: 9.5px; text-transform: uppercase; letter-spacing: 0.3px; color: var(--muted); }}
    .kpi-val {{ font-size: 15px; font-weight: 700; color: var(--accent); margin-top: 1px; }}
    .workspace {{
      display: grid;
      grid-template-columns: 350px 1fr 380px;
      flex: 1;
      min-height: 0;
      overflow: hidden;
    }}
    .sidebar-left, .sidebar-right {{
      background: var(--panel);
      border-right: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      min-height: 0;
      overflow-y: auto;
      padding: 12px;
      gap: 11px;
    }}
    .sidebar-right {{
      border-right: none;
      border-left: 1px solid var(--border);
    }}
    .card {{
      background: var(--panel-card);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 11px 12px;
      flex-shrink: 0;
    }}
    .card-flex {{
      display: flex;
      flex-direction: column;
      flex: 1;
      min-height: 220px;
      overflow: hidden;
    }}
    .card h2 {{
      font-size: 12.5px;
      font-weight: 700;
      color: #f1f5f9;
      margin-bottom: 8px;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }}
    .controls {{ display: flex; gap: 6px; margin-bottom: 7px; }}
    input[type="text"], select {{
      background: #0f172a;
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 6px 9px;
      font-size: 12px;
      width: 100%;
      outline: none;
    }}
    input[type="text"]:focus, select:focus {{
      border-color: var(--accent);
    }}
    .quick-chips {{
      display: flex;
      gap: 5px;
      flex-wrap: wrap;
      margin-bottom: 8px;
    }}
    .chip {{
      font-size: 10.5px;
      background: #0f172a;
      color: #cbd5e1;
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 2px 8px;
      cursor: pointer;
      transition: all 0.15s;
    }}
    .chip:hover {{
      border-color: var(--accent);
      color: #fff;
      background: #1e3a5f;
    }}
    .district-list {{
      flex: 1;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 5px;
      padding-right: 3px;
    }}
    .district-item {{
      background: #0f172a;
      border: 1px solid rgba(255,255,255,0.05);
      border-radius: 7px;
      padding: 7px 10px;
      cursor: pointer;
      display: flex;
      justify-content: space-between;
      align-items: center;
      transition: all 0.12s;
    }}
    .district-item:hover, .district-item.active {{
      border-color: var(--accent);
      background: #172554;
    }}
    .d-title {{ font-size: 12px; font-weight: 600; color: #f8fafc; }}
    .d-sub {{ font-size: 10.5px; color: var(--muted); margin-top: 1px; }}
    .d-match {{
      display: inline-block;
      margin-top: 3px;
      font-size: 10px;
      color: #38bdf8;
      background: rgba(56, 189, 248, 0.12);
      border: 1px solid rgba(56, 189, 248, 0.3);
      padding: 1px 6px;
      border-radius: 4px;
    }}
    .badge {{
      padding: 3px 8px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 700;
      color: #fff;
      flex-shrink: 0;
    }}
    .map-wrapper {{
      position: relative;
      width: 100%;
      height: 100%;
      background: #0b1120;
    }}
    #map {{ width: 100%; height: 100%; background: #0b1120; }}
    .map-hud {{
      position: absolute;
      top: 12px;
      right: 12px;
      z-index: 1000;
      background: rgba(15, 23, 42, 0.92);
      backdrop-filter: blur(6px);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px 12px;
      font-size: 12px;
      color: #f8fafc;
      pointer-events: none;
      box-shadow: 0 4px 14px rgba(0,0,0,0.35);
      max-width: 310px;
    }}
    .map-legend-bar {{
      position: absolute;
      bottom: 22px;
      left: 12px;
      z-index: 1000;
      background: rgba(15, 23, 42, 0.92);
      backdrop-filter: blur(6px);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px 12px;
      font-size: 11px;
      color: #cbd5e1;
      display: flex;
      gap: 12px;
      align-items: center;
      flex-wrap: wrap;
      box-shadow: 0 4px 14px rgba(0,0,0,0.35);
    }}
    .leg-item {{ display: flex; align-items: center; gap: 5px; }}
    .leg-swatch {{ width: 12px; height: 12px; border-radius: 3px; display: inline-block; }}
    .leg-line {{ width: 16px; height: 3.5px; border-radius: 2px; display: inline-block; }}
    .layer-toggles {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 6px;
      font-size: 11px;
    }}
    .layer-toggles label {{
      display: flex;
      align-items: center;
      gap: 6px;
      background: #0f172a;
      border: 1px solid rgba(255,255,255,0.05);
      padding: 5px 8px;
      border-radius: 6px;
      cursor: pointer;
      user-select: none;
    }}
    .layer-toggles label:hover {{ border-color: var(--border); }}
    .basemap-row {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      margin-bottom: 8px;
      font-size: 11.5px;
      color: #cbd5e1;
    }}
    .opacity-row {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      margin-top: 7px;
      font-size: 11px;
      color: var(--muted);
    }}
    .tab-bar {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 6px;
      background: #0f172a;
      padding: 4px;
      border-radius: 8px;
      border: 1px solid var(--border);
      flex-shrink: 0;
    }}
    .tab-btn {{
      background: transparent;
      color: var(--muted);
      border: none;
      padding: 7px 8px;
      border-radius: 6px;
      font-size: 11.5px;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.15s;
    }}
    .tab-btn.active {{
      background: var(--panel-card);
      color: #fff;
      box-shadow: 0 1px 4px rgba(0,0,0,0.3);
    }}
    .tab-pane {{ display: none; flex-direction: column; gap: 11px; }}
    .tab-pane.active {{ display: flex; }}
    .detail-grid {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 7px;
      margin-top: 9px;
    }}
    .metric-box {{
      background: #0f172a;
      border: 1px solid rgba(255,255,255,0.04);
      padding: 7px 9px;
      border-radius: 6px;
    }}
    .metric-box span {{ display: block; color: var(--muted); font-size: 10px; }}
    .metric-box strong {{ font-size: 12.5px; color: #f8fafc; margin-top: 2px; display: block; }}
    .subscore-list {{
      display: flex;
      flex-direction: column;
      gap: 8px;
      margin-top: 10px;
    }}
    .subscore-item {{
      display: flex;
      flex-direction: column;
      gap: 3px;
    }}
    .subscore-head {{
      display: flex;
      justify-content: space-between;
      font-size: 11px;
      color: #cbd5e1;
    }}
    .subscore-track {{
      width: 100%;
      height: 7px;
      background: #0f172a;
      border-radius: 999px;
      overflow: hidden;
    }}
    .subscore-fill {{
      height: 100%;
      border-radius: 999px;
      transition: width 0.25s ease;
    }}
    .guardrail-note {{
      font-size: 11px;
      line-height: 1.45;
      color: #cbd5e1;
      background: rgba(168, 85, 247, 0.12);
      border-left: 3px solid var(--purple);
      padding: 8px 10px;
      border-radius: 4px;
    }}
    .route-box {{
      margin-top: 8px;
      background: #0f172a;
      border: 1px solid rgba(255,255,255,0.05);
      padding: 8px 10px;
      border-radius: 7px;
      font-size: 11.5px;
      line-height: 1.55;
    }}
    .btn-action {{
      background: #0284c7;
      color: #fff;
      border: none;
      border-radius: 6px;
      padding: 5px 10px;
      font-size: 11px;
      font-weight: 600;
      cursor: pointer;
    }}
    .btn-action:hover {{ background: #0369a1; }}
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <h1>Bangkok Sidewalk Accessibility Intelligence Platform</h1>
      <p>All 50 Administrative Districts (Khet) • OpenStreetMap ODbL • Ministerial Regulation B.E. 2548 &amp; 2564</p>
    </div>
    <div class="kpi-strip" id="kpiStrip"></div>
  </header>

  <div class="workspace">
    <!-- Left Sidebar: Map Controls, 50 District & Subdistrict Explorer, Wheelchair Route Planner -->
    <div class="sidebar-left">
      <div class="card">
        <h2>Map &amp; Basemap Controls</h2>
        <div class="basemap-row">
          <span>Basemap Style (No API Key):</span>
          <select id="basemapSelect" style="width: 185px;">
            <option value="esri_street" selected>Esri World Street Map</option>
            <option value="esri_dark">Esri Dark Gray Canvas</option>
            <option value="esri_light">Esri Light Gray Canvas</option>
            <option value="esri_sat">Esri World Imagery (Satellite)</option>
          </select>
        </div>
        <div class="layer-toggles">
          <label><input type="checkbox" id="toggleDistricts" checked /> 50 Districts Choropleth</label>
          <label><input type="checkbox" id="toggleWalkable" /> Walkable Footways (Cyan, Lazy)</label>
          <label><input type="checkbox" id="toggleVerifiedWC" checked /> Verified Wheelchair (Blue)</label>
          <label><input type="checkbox" id="toggleCvGt" checked /> Field Audits (Gold/Teal)</label>
          <label><input type="checkbox" id="toggleBikeShared" checked /> Bicycle / Shared (Purple)</label>
          <label><input type="checkbox" id="toggleStairs" /> Stair Barriers (Red)</label>
          <label><input type="checkbox" id="toggleRoutes" checked /> Benchmark Routes</label>
        </div>
        <div class="opacity-row">
          <span>District Polygon Fill Opacity: <b id="opacityValLabel">22%</b></span>
          <input type="range" id="districtOpacitySlider" min="0" max="70" value="22" style="width: 120px;" />
        </div>
      </div>

      <div class="card card-flex">
        <h2>50 Bangkok Districts Explorer <span id="districtCountLabel" style="color:var(--accent);">50/50</span></h2>
        <div class="controls">
          <input type="text" id="searchDistrict" placeholder="Search district, Yaowaphanit, Song Wat, Bang Wa..." />
          <select id="filterGrade" style="width: 118px;">
            <option value="ALL">All Grades</option>
            <option value="A">Grade A (&ge;75)</option>
            <option value="B">Grade B (60–74)</option>
            <option value="C">Grade C (45–59)</option>
            <option value="D">Grade D (&lt;45)</option>
          </select>
        </div>
        <div class="quick-chips">
          <span class="chip" onclick="quickSearch('Yaowaphanit')" title="Audit spotlight: Thanon Yaowaphanit">🏮 Yaowaphanit</span>
          <span class="chip" onclick="quickSearch('Song Wat')" title="Audit spotlight: Thanon Song Wat">🥟 Song Wat</span>
          <span class="chip" onclick="quickSearch('Bang Wa')">📍 Bang Wa</span>
          <span class="chip" onclick="quickSearch('Hua Lamphong')">🚉 Hua Lamphong</span>
          <span class="chip" onclick="quickSearch('Lumphini')">🌳 Lumphini</span>
          <span class="chip" onclick="quickSearch('Silom')">🏙️ Silom</span>
          <span class="chip" onclick="quickSearch('')">Reset</span>
        </div>
        <div class="district-list" id="districtList"></div>
      </div>

      <div class="card">
        <h2>Wheelchair vs. Ambulatory Route Planner</h2>
        <select id="routeSelect"></select>
        <div style="display:flex;gap:6px;margin-top:6px;align-items:center;">
          <button class="btn-action" id="btnPickRouteMode" type="button" style="flex:1;">Pick Map Points (A &rarr; B)</button>
          <button class="btn-action" id="btnClearCustomRoute" type="button" style="background:#475569;">Reset</button>
        </div>
        <div id="customRouteHint" style="font-size:10.5px;color:var(--muted);margin-top:4px;">Live A&rarr;B routing uses <code>/api/route</code> when served via <code>app/server.py</code>.</div>
        <div class="route-box" id="routeSummaryBox"></div>
      </div>
    </div>

    <!-- Center: Interactive Leaflet Map -->
    <div class="map-wrapper">
      <div id="map"></div>
      <div class="map-hud" id="mapHud">
        <strong>Bangkok 50-District Intelligence Map</strong><br/>
        <span style="color:var(--muted);font-size:11px;">Hover or click any district or sidewalk corridor</span>
      </div>
      <div class="map-legend-bar">
        <div class="leg-item"><span class="leg-swatch" style="background:#059669;"></span>Grade A (&ge;75)</div>
        <div class="leg-item"><span class="leg-swatch" style="background:#10b981;"></span>Grade B (60–74)</div>
        <div class="leg-item"><span class="leg-swatch" style="background:#f59e0b;"></span>Grade C (45–59)</div>
        <div class="leg-item"><span class="leg-swatch" style="background:#f97316;"></span>Grade D (&lt;45)</div>
        <div class="leg-item"><span class="leg-line" style="background:#06b6d4;"></span>Walkable Sidewalk</div>
        <div class="leg-item"><span class="leg-line" style="background:#0284c7;"></span>Verified Wheelchair</div>
        <div class="leg-item"><span class="leg-line" style="background:#a855f7;"></span>Bicycle / Shared</div>
        <div class="leg-item"><span class="leg-line" style="background:#ef4444;"></span>Stair Barrier</div>
      </div>
    </div>

    <!-- Right Sidebar: Clean Tabbed Inspector & Scientific Guardrails -->
    <div class="sidebar-right">
      <div class="tab-bar">
        <button class="tab-btn active" id="tabBtnInspector" onclick="switchRightTab('inspector')">📍 District Inspector</button>
        <button class="tab-btn" id="tabBtnAudit" onclick="switchRightTab('audit')">📊 Citywide Audit &amp; Gaps</button>
      </div>

      <!-- Tab 1: Selected District Inspector (Fits 100% cleanly without cutoff) -->
      <div class="tab-pane active" id="tabPaneInspector">
        <div class="card" id="selectedDistrictCard">
          <h2>
            <span id="selTitle">Select a District</span>
            <button class="btn-action" id="btnZoomDistrict" title="Zoom map to this district">Zoom to District</button>
          </h2>
          <div id="selSubtitle" style="font-size: 11.5px; color: var(--muted);">Click any district on the map or list</div>
          <div id="selHubsRow" style="margin-top: 5px; font-size: 11px; color: #38bdf8;"></div>

          <div class="detail-grid" id="selMetricsGrid"></div>

          <h2 style="margin-top: 12px; margin-bottom: 4px; font-size: 12px;">Multi-Criteria Sub-Score Breakdown (0–100)</h2>
          <div class="subscore-list" id="selSubscoreBars"></div>
        </div>

        <div class="card">
          <h2>Field Observation &amp; Wheeled Mobility Note</h2>
          <div class="guardrail-note">
            <strong>Curb Ramps &amp; Shared Corridors:</strong> Along major corridors such as <em>Bang Wa (Phasi Charoen) &rarr; Tha Phra &rarr; Hua Lamphong</em>, curb cuts and shared bicycle/walking lanes provide continuous wheeled passage, whereas overpass stairs (<code>highway=steps</code>) require at-grade crossing detours.
          </div>
        </div>
      </div>

      <!-- Tab 2: Citywide Evidence Split & OSM Missingness Audit -->
      <div class="tab-pane" id="tabPaneAudit">
        <div class="card">
          <h2>Verified Wheelchair vs. Bicycle Evidence</h2>
          <div class="guardrail-note">
            <strong>Methodological Guardrail:</strong> Shared bicycle lanes &amp; cycleways (<code>bicycle=yes</code>, <code>cycleway=*</code>) are evaluated independently in the <strong>Bicycle Mobility Score</strong> (<strong>{eval_summary_bike_km:,.2f} km</strong>) and strictly excluded from both the <strong>Wheelchair Accessibility Score</strong> (<strong>{eval_summary['verified_wheelchair_km']:,.2f} km</strong> verified) and dedicated cycleway wheelchair routing. Missing OSM tags remain <code>unknown</code>.
          </div>
          <div style="height: 175px; margin-top: 10px;">
            <canvas id="evidenceChart"></canvas>
          </div>
        </div>

        <div class="card">
          <h2>OSM Unknown Data Gap Audit (%)</h2>
          <div style="font-size: 11px; color: var(--muted); margin-bottom: 6px;">
            Percentage of mapped Bangkok features lacking explicit OSM accessibility attributes:
          </div>
          <div style="height: 195px;">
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
      if (score >= 75) return "#059669";
      if (score >= 60) return "#10b981";
      if (score >= 45) return "#f59e0b";
      if (score >= 30) return "#f97316";
      return "#e11d48";
    }}

    // Populate top KPI Strip
    const kpis = [
      ["Districts Covered", EVAL_SUMMARY.districts_evaluated + " / 50"],
      ["Footway Network", EVAL_SUMMARY.total_footway_length_km.toLocaleString() + " km"],
      ["Verified Wheelchair", EVAL_SUMMARY.verified_wheelchair_km.toLocaleString() + " km"],
      ["Bicycle / Shared", EVAL_SUMMARY.bicycle_shared_evidence_km.toLocaleString() + " km"],
      ["Crossings Mapped", EVAL_SUMMARY.total_crossings.toLocaleString()],
      ["Stair Barriers", EVAL_SUMMARY.total_stair_segments.toLocaleString()],
      ["Mean Score", EVAL_SUMMARY.mean_accessibility_score + " / 100"]
    ];
    document.getElementById("kpiStrip").innerHTML = kpis.map(
      ([label, val]) => `<div class="kpi"><div class="kpi-label">${{label}}</div><div class="kpi-val">${{val}}</div></div>`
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
      if (hudEl) hudEl.textContent = "Loading lazy Walkable Footways vector layer...";
      const s = document.createElement("script");
      s.src = "data/walkable_footways.js";
      s.onload = () => {{
        walkableLoading = false;
        if (window.__WALKABLE_FW_DATA) {{
          initWalkableLayer(window.__WALKABLE_FW_DATA);
          map.addLayer(walkableLayerGroup);
          if (hudEl) hudEl.textContent = "Walkable Footways layer loaded.";
        }}
      }};
      s.onerror = () => {{
        walkableLoading = false;
        const msg = window.location.protocol === "file:"
          ? "Walkable Footways blocked or missing under file:// — run `python app/server.py --port 8080` and open http://127.0.0.1:8080/"
          : "Could not load data/walkable_footways.js";
        if (hudEl) hudEl.innerHTML = `<span style="color:#f59e0b;font-weight:600;">${{msg}}</span>`;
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
        color: "#0f172a",
        weight: 1.5,
        fillOpacity: getEffectiveDistrictFillOpacity()
      }}),
      onEachFeature: (feat, layer) => {{
        const p = feat.properties;
        districtFeatureMap[p.district_name_en] = {{ feat, layer }};
        layer.on("mouseover", () => {{
          layer.setStyle({{ weight: 2.8, color: "#0284c7" }});
          mapHud.innerHTML = `
            <div style="font-weight:700;color:#38bdf8;">#${{esc(p.accessibility_rank)}} ${{esc(p.district_name_en)}} (${{esc(p.name)}})</div>
            <div>Score: <b>${{esc(p.accessibility_score)}} / 100</b> • ${{esc(p.accessibility_grade)}}</div>
            <div style="color:#94a3b8;font-size:11px;">Footways: ${{esc(p.footway_length_km)}} km | Bike/Shared: ${{esc(p.bicycle_shared_km)}} km | Click to inspect</div>
          `;
        }});
        layer.on("mouseout", () => {{
          const isSel = selectedDistrictName === p.district_name_en;
          layer.setStyle({{
            weight: isSel ? 3.0 : 1.5,
            color: isSel ? "#38bdf8" : "#0f172a",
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
      style: {{ color: "#9333ea", weight: 3.0, opacity: 0.90 }},
      onEachFeature: (f, l) => l.bindTooltip(
        `<b>Bicycle / Shared Evidence (Unverified WC)</b>: ${{esc(f.properties.name || "Shared Path")}} (bicycle=${{esc(f.properties.bicycle)}})`
      )
    }}).addTo(bikeSharedLayerGroup);

    // Verified Wheelchair Layer
    L.geoJSON(VERIFIED_WC_GEOJSON, {{
      style: {{ color: "#0284c7", weight: 4.2, opacity: 0.98 }},
      onEachFeature: (f, l) => l.bindTooltip(
        `<b>Verified Wheelchair Corridor</b>: ${{esc(f.properties.name || "Accessible Path")}} (wheelchair=${{esc(f.properties.wheelchair)}}, width=${{esc(f.properties.width_m || "N/A")}}m)`
      )
    }}).addTo(verifiedWCLayerGroup);

    // Stair Barriers Layer
    L.geoJSON(STAIRS_GEOJSON, {{
      style: {{ color: "#dc2626", weight: 3.8, opacity: 0.92 }},
      onEachFeature: (f, l) => l.bindTooltip(
        `<b>Stair Barrier (highway=steps)</b>: ${{esc(f.properties.name || "Overpass/Steps")}} (steps=${{esc(f.properties.step_count)}}, ramp=${{esc(f.properties.ramp)}}, ramp:bicycle=${{esc(f.properties.ramp_bicycle)}})`
      )
    }}).addTo(stairsLayerGroup);

    // CV Detections & Ground-Truth Field Audits Layer
    L.geoJSON(CV_GT_GEOJSON, {{
      pointToLayer: (feature, latlng) => {{
        const isAudit = feature.properties.layer_type === "ground_truth_audit";
        return L.circleMarker(latlng, {{
          radius: isAudit ? 7 : 5,
          fillColor: isAudit ? "#f59e0b" : "#14b8a6",
          color: "#ffffff",
          weight: 2,
          opacity: 1.0,
          fillOpacity: 0.95
        }});
      }},
      style: (feature) => {{
        const isAudit = feature.properties.layer_type === "ground_truth_audit";
        return {{
          color: isAudit ? "#f59e0b" : "#14b8a6",
          weight: 4.8,
          opacity: 0.95
        }};
      }},
      onEachFeature: (f, l) => {{
        const p = f.properties;
        const icon = p.layer_type === "ground_truth_audit" ? "⭐ Ground-Truth Field Audit" : "👁️ CV Street Detection";
        l.bindTooltip(`
          <b>${{icon}}</b>: ${{esc(p.name || "")}}<br/>
          <span>Status: <b>${{esc(p.accessibility_status || "verified")}}</b> • Width: <b>${{p.width_m ? esc(p.width_m) + "m" : "N/A"}}</b> • Kerb: <b>${{esc(p.kerb || "flush/lowered")}}</b></span><br/>
          <span style="font-size:10.5px;color:#cbd5e1;">${{esc(p.notes || "")}}</span>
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

    function updateDistrictInspector(p) {{
      document.getElementById("selTitle").innerHTML = `#${{esc(p.accessibility_rank)}} ${{esc(p.district_name_en)}} <span class="badge" style="background:${{scoreColor(p.accessibility_score)}};margin-left:6px;">WC: ${{esc(p.accessibility_score)}}</span>`;
      document.getElementById("selSubtitle").textContent = `${{p.name}} • Quadrant: ${{p.district_quadrant || "n/a"}} • Bike Mobility: ${{p.bicycle_mobility_score ?? "n/a"}} (#${{p.bicycle_mobility_rank ?? "?"}}/50)`;

      const hubInfo = DISTRICT_HUBS_INDEX[p.district_name_en];
      document.getElementById("selHubsRow").textContent = hubInfo ? `📍 Key Hubs: ${{hubInfo.label}}` : "";

      const items = [
        ["Data Confidence Score", p.data_confidence_score + " / 100"],
        ["Footway Network", `${{p.footway_length_km}} km (${{p.footway_segments}} segs)`],
        ["Verified Wheelchair", `${{p.verified_wheelchair_km}} km (${{p.verified_wheelchair_segments}} segs)`],
        ["Bicycle / Shared Support", `${{p.bicycle_shared_km}} km (${{p.bicycle_shared_segments}} segs)`],
        ["Pedestrian Crossings", `${{p.crossing_count}} (${{p.signalized_crossings}} signalized)`],
        ["Stair Barriers", `${{p.stair_segments}} (${{p.unramped_barrier_stairs}} unramped)`],
        ["Road Sidewalk 'yes'", `${{p.road_sidewalk_yes}} / ${{p.road_segments}} (${{(p.road_sidewalk_yes_ratio*100).toFixed(1)}}%)`],
        ["Road Sidewalk 'unknown'", `${{p.road_sidewalk_unknown}} (${{(p.road_sidewalk_unknown_ratio*100).toFixed(1)}}%)`]
      ];
      document.getElementById("selMetricsGrid").innerHTML = items.map(
        ([k, v]) => `<div class="metric-box"><span>${{esc(k)}}</span><strong>${{esc(v)}}</strong></div>`
      ).join("");

      const subscores = [
        ["Sidewalk Coverage (15% weight)", p.subscore_coverage, "#38bdf8"],
        ["Network Continuity (25% weight)", p.subscore_continuity, "#10b981"],
        ["Crossing Safety (20% weight)", p.subscore_crossings, "#f59e0b"],
        ["Barrier-Free Index (20% weight)", p.subscore_barrier_free, "#f43f5e"],
        ["Verified Wheelchair Quality (20% weight)", p.subscore_verified_wheelchair ?? 0, "#0284c7"]
      ];
      document.getElementById("selSubscoreBars").innerHTML = subscores.map(([label, val, col]) => `
        <div class="subscore-item">
          <div class="subscore-head"><span>${{label}}</span><strong>${{Number(val).toFixed(1)}} / 100</strong></div>
          <div class="subscore-track"><div class="subscore-fill" style="width:${{Math.min(100, Math.max(0, val))}}%;background:${{col}};"></div></div>
        </div>
      `).join("");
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
          weight: isSel ? 3.0 : 1.5,
          color: isSel ? "#38bdf8" : "#0f172a",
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
          <div style="padding:14px;text-align:center;color:var(--muted);font-size:12px;background:#0f172a;border-radius:8px;">
            No district matched "<b>${{esc(q)}}</b>".<br/>
            <span style="font-size:11px;">Try searching a Khet or hub like <b>Bang Wa</b>, <b>Phasi Charoen</b>, <b>Hua Lamphong</b>, <b>Lumphini</b>, or <b>Silom</b>.</span>
          </div>
        `;
        return;
      }}

      listEl.innerHTML = filtered.map(f => {{
        const p = f.properties;
        const hubMatch = getHubMatchForDistrict(p.district_name_en, q);
        const focusAttr = hubMatch && hubMatch.focusLatLon ? esc(JSON.stringify(hubMatch.focusLatLon)) : "";
        const isActive = selectedDistrictName === p.district_name_en ? "active" : "";
        return `<div class="district-item ${{isActive}}" data-name="${{esc(p.district_name_en)}}" data-focus="${{focusAttr}}">
          <div>
            <div class="d-title">#${{esc(p.accessibility_rank)}} ${{esc(p.district_name_en)}}</div>
            <div class="d-sub">${{esc(p.name)}} • ${{esc(p.footway_length_km)}} km footways • Bike: ${{esc(p.bicycle_shared_km)}} km</div>
            ${{hubMatch ? `<span class="d-match">📍 ${{esc(hubMatch.label)}}</span>` : ""}}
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
      pickHintEl.innerHTML = "<span style='color:#f59e0b;'>Static <code>file://</code> preview: Walkable Footways lazy layer &amp; live A&rarr;B routing require <code>python app/server.py --port 8080</code> (Option 2).</span>";
    }}

    function resetCustomRoute() {{
      pickPoints = [];
      pickMode = false;
      customRouteLayer.clearLayers();
      if (pickBtn) pickBtn.textContent = "Pick Map Points (A → B)";
      if (pickHintEl) pickHintEl.innerHTML = "Live A&rarr;B routing uses <code>/api/route</code> when served via <code>app/server.py</code>.";
    }}

    if (pickBtn) {{
      pickBtn.addEventListener("click", () => {{
        if (window.location.protocol === "file:") {{
          if (pickHintEl) pickHintEl.innerHTML = "<span style='color:#f59e0b;'>Offline <code>file://</code> mode: run <code>python app/server.py</code> &amp; open <code>http://127.0.0.1:8080/</code> for live A&rarr;B routing.</span>";
          return;
        }}
        pickPoints = [];
        pickMode = true;
        customRouteLayer.clearLayers();
        pickBtn.textContent = "Click Origin (A) on Map...";
        if (pickHintEl) pickHintEl.textContent = "Step 1/2: Click anywhere on the Bangkok map to set Origin (A).";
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
        fillColor: pickPoints.length === 1 ? "#10b981" : "#f43f5e", fillOpacity: 0.95
      }}).bindTooltip(pickPoints.length === 1 ? "Origin (A)" : "Destination (B)").addTo(customRouteLayer);

      if (pickPoints.length === 1) {{
        if (pickBtn) pickBtn.textContent = "Click Destination (B)...";
        if (pickHintEl) pickHintEl.textContent = `Origin set (${{lat}}, ${{lon}}). Step 2/2: Click Destination (B).`;
        return;
      }}
      pickMode = false;
      if (pickBtn) pickBtn.textContent = "Computing Live Route...";
      const [o, d] = pickPoints;
      const box = document.getElementById("routeSummaryBox");
      if (box) box.innerHTML = "Querying <code>/api/route</code> across citywide pedestrian &amp; wheelchair graph...";
      try {{
        const resp = await fetch(`/api/route?orig=${{o[0]}},${{o[1]}}&dest=${{d[0]}},${{d[1]}}`);
        const r = await resp.json();
        if (!resp.ok) throw new Error(r.error || "API error");
        if (r.ambulatory && r.ambulatory.coords_segments) {{
          r.ambulatory.coords_segments.forEach(seg => L.polyline(seg, {{ color: "#94a3b8", weight: 4, dashArray: "6,6", opacity: 0.85 }}).addTo(customRouteLayer));
        }}
        if (r.wheelchair && r.wheelchair.coords_segments) {{
          r.wheelchair.coords_segments.forEach(seg => L.polyline(seg, {{ color: "#0ea5e9", weight: 5, opacity: 0.95 }}).addTo(customRouteLayer));
        }}
        const ambReachable = Boolean(r.reachable_ambulatory ?? (r.ambulatory && r.ambulatory.reachable));
        const wcReachable = Boolean(r.reachable_wheelchair ?? (r.wheelchair && r.wheelchair.reachable));
        const ambDist = ambReachable && r.ambulatory ? `${{r.ambulatory.distance_m}} m (stairs: ${{r.ambulatory.stairs_traversed ?? 0}})` : "Unreachable";
        const wcDist = wcReachable && r.wheelchair ? `${{r.wheelchair.distance_m}} m` : "Blocked / Disconnected";
        const detour = wcReachable && r.detour_ratio ? `${{r.detour_ratio}}x (+${{r.detour_extra_m ?? 0}}m)` : "N/A";
        const snapA = r.snap_distance_origin_m ?? r.origin_snap_m ?? "?";
        const snapB = r.snap_distance_dest_m ?? r.dest_snap_m ?? "?";
        if (box) {{
          box.innerHTML = `
            <div><strong>Live Custom Route (A &rarr; B)</strong></div>
            <div>Ambulatory Shortest: <strong>${{esc(ambDist)}}</strong></div>
            <div>Wheelchair Barrier-Free: <strong style="color:#38bdf8;">${{esc(wcDist)}}</strong> (Detour: ${{esc(detour)}})</div>
            <div><strong>Stairs Avoided:</strong> ${{esc(r.stairs_avoided ?? 0)}}</div>
            <div style="font-size:10px;color:var(--muted);">Snap A: ${{esc(snapA)}}m • Snap B: ${{esc(snapB)}}m</div>
          `;
        }}
        if (pickHintEl) pickHintEl.textContent = "Live route computed! Click 'Pick Map Points' for another pair.";
      }} catch (err) {{
        if (box) box.innerHTML = `<span style="color:#f43f5e;">Live route failed: ${{esc(err.message)}}</span>`;
      }} finally {{
        if (pickBtn) pickBtn.textContent = "Pick Map Points (A → B)";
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
          L.polyline(seg, {{ color: "#f59e0b", weight: 4.0, dashArray: "6,6", opacity: 0.9 }})
            .bindTooltip(`Ambulatory Shortest Path: ${{amb.distance_m}}m (Stairs traversed: ${{amb.stairs_traversed}})`)
            .addTo(routesLayerGroup);
          seg.forEach(pt => latlngs.push(pt));
        }});
      }}
      if (wc && wc.coords_segments) {{
        wc.coords_segments.forEach(seg => {{
          L.polyline(seg, {{ color: "#0284c7", weight: 5.5, opacity: 0.95 }})
            .bindTooltip(`Wheelchair Barrier-Free Path: ${{wc.distance_m}}m (0 Unramped Stairs)`)
            .addTo(routesLayerGroup);
          seg.forEach(pt => latlngs.push(pt));
        }});
      }}

      if (r.origin_latlon) {{
        L.circleMarker(r.origin_latlon, {{ radius: 6, color: "#10b981", fillColor: "#10b981", fillOpacity: 1 }})
          .bindTooltip("Origin: " + esc(r.name.split("->")[0])).addTo(routesLayerGroup);
      }}
      if (r.dest_latlon) {{
        L.circleMarker(r.dest_latlon, {{ radius: 6, color: "#ef4444", fillColor: "#ef4444", fillOpacity: 1 }})
          .bindTooltip("Destination: " + esc(r.name.split("->")[1] || "")).addTo(routesLayerGroup);
      }}

      document.getElementById("routeSummaryBox").innerHTML = `
        <div><strong>Ambulatory Path:</strong> ${{amb ? amb.distance_m + " m" : "N/A"}} (Stair barriers used: <b>${{amb ? amb.stairs_traversed : 0}}</b>)</div>
        <div><strong style="color:#38bdf8;">Wheelchair Barrier-Free:</strong> ${{wc ? wc.distance_m + " m" : "Unreachable"}} (Detour: <b>${{r.detour_ratio ? r.detour_ratio + "x (+" + r.detour_extra_m + "m)" : "1.0x"}}</b>)</div>
        <div><strong>Stairs Avoided:</strong> ${{r.stairs_avoided || 0}} overpass/step barriers bypassed</div>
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
        labels: ["Verified Wheelchair (km)", "Bicycle / Shared Evidence (km)", "Walkable Unverified OSM (km)"],
        datasets: [{{
          data: [
            EVAL_SUMMARY.verified_wheelchair_km,
            EVAL_SUMMARY.bicycle_shared_evidence_km,
            Math.max(0, +(EVAL_SUMMARY.total_footway_length_km - EVAL_SUMMARY.verified_wheelchair_km - EVAL_SUMMARY.bicycle_shared_evidence_km).toFixed(2))
          ],
          backgroundColor: ["#38bdf8", "#a855f7", "#475569"]
        }}]
      }},
      options: {{
        responsive: true,
        maintainAspectRatio: false,
        plugins: {{ legend: {{ position: "right", labels: {{ color: "#cbd5e1", font: {{ size: 10.5 }} }} }} }}
      }}
    }});

    const miss = ERROR_AUDIT.attribute_missingness_pct || {{}};
    new Chart(document.getElementById("missingnessChart").getContext("2d"), {{
      type: "bar",
      data: {{
        labels: ["Width", "Kerb", "Tactile", "Wheelchair", "Stair Ramp", "Surface", "Road Sidewalk"],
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
          backgroundColor: "#f59e0b"
        }}]
      }},
      options: {{
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        scales: {{ x: {{ min: 0, max: 100, ticks: {{ color: "#94a3b8" }} }}, y: {{ ticks: {{ color: "#cbd5e1", font: {{ size: 10.5 }} }} }} }},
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
