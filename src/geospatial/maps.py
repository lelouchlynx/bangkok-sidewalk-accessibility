"""
Bangkok-Wide & Corridor Cartographic Mapping Module.

Generates interactive Folium web maps and publication-grade static choropleths
for all 50 Bangkok administrative districts, distinguishing verified wheelchair
infrastructure, shared bicycle-pedestrian supporting evidence, stair barriers,
and wheelchair-accessible routing.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import folium
from folium import Element, FeatureGroup, LayerControl
import geopandas as gpd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import matplotlib.patches as mpatches
import networkx as nx

from src.network.routing import BENCHMARK_OD_PAIRS, compute_accessible_route

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def _score_to_color(score: float) -> str:
    """Map [0, 100] accessibility score to a colorblind-safe Viridis/Emerald palette."""
    if score >= 75.0:
        return "#059669"  # Emerald 600 (Grade A)
    if score >= 60.0:
        return "#10b981"  # Emerald 500 (Grade B)
    if score >= 45.0:
        return "#f59e0b"  # Amber 500 (Grade C)
    if score >= 30.0:
        return "#f97316"  # Orange 500 (Grade D)
    return "#e11d48"      # Rose 600 (Grade E)


def create_bangkok_districts_interactive_map(
    gdf_scored_districts: gpd.GeoDataFrame,
    bangkok_layers: Dict[str, gpd.GeoDataFrame],
    G_lumphini: Optional[nx.Graph] = None,
    output_html_path: Path = Path("reports/figures/bangkok_50_districts_accessibility_map.html"),
) -> Path:
    """
    Create an interactive Bangkok-wide 50-district accessibility intelligence map
    with district choropleth, verified wheelchair vs. bicycle evidence layers,
    stair barriers, and interactive wheelchair routing comparison.
    """
    output_html_path.parent.mkdir(parents=True, exist_ok=True)

    m = folium.Map(
        location=[13.7563, 100.5418],
        zoom_start=11,
        tiles=None,
        control_scale=True,
    )

    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
        name="Esri World Street Map (No API Key)",
        attr="Tiles &copy; Esri &mdash; Source: Esri, DeLorme, NAVTEQ, USGS, Intermap, iPC, NRCAN, Esri Thailand, TomTom",
        max_zoom=19,
        control=True,
    ).add_to(m)

    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        name="Esri Light Gray Canvas",
        attr="Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ",
        max_zoom=16,
        control=True,
    ).add_to(m)

    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        name="Esri Dark Gray Canvas",
        attr="Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ",
        max_zoom=16,
        control=True,
    ).add_to(m)

    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        name="Esri World Imagery (Satellite)",
        attr="Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics",
        max_zoom=19,
        control=True,
    ).add_to(m)

    # 1. 50 Bangkok Districts Choropleth Layer
    if not gdf_scored_districts.empty:
        dist_fg = FeatureGroup(name="50 Bangkok Districts — Accessibility Score", show=True)
        folium.GeoJson(
            gdf_scored_districts,
            style_function=lambda feat: {
                "fillColor": _score_to_color(float(feat["properties"].get("accessibility_score", 0.0))),
                "color": "#1e293b",
                "weight": 1.6,
                "fillOpacity": 0.30,
            },
            highlight_function=lambda feat: {
                "weight": 3.0,
                "color": "#0284c7",
                "fillOpacity": 0.48,
            },
            tooltip=folium.GeoJsonTooltip(
                fields=[
                    "accessibility_rank",
                    "district_name_en",
                    "name",
                    "accessibility_score",
                    "accessibility_grade",
                    "bicycle_mobility_score",
                    "bicycle_mobility_rank",
                    "data_confidence_score",
                    "district_quadrant",
                    "footway_length_km",
                    "verified_wheelchair_km",
                    "bicycle_shared_km",
                    "crossing_count",
                    "stair_segments",
                    "arterial_sidewalk_yes_ratio",
                ],
                aliases=[
                    "Bangkok Rank (#/50):",
                    "District (EN):",
                    "District (TH):",
                    "Wheelchair Score (0-100):",
                    "Wheelchair Grade:",
                    "Bicycle Mobility Score (0-100):",
                    "Bicycle Rank (#/50):",
                    "Data Confidence (0-100):",
                    "2D Quadrant:",
                    "Footway Network (km):",
                    "Verified Wheelchair (km):",
                    "Bicycle/Shared Evidence (km):",
                    "Pedestrian Crossings:",
                    "Stair Barriers:",
                    "Arterial Sidewalk Coverage Ratio:",
                ],
                localize=True,
            ),
        ).add_to(dist_fg)
        dist_fg.add_to(m)

    # 2. Verified Wheelchair vs. Bicycle/Shared Evidence Corridors (Citywide)
    fw = bangkok_layers.get("footways", gpd.GeoDataFrame())
    if not fw.empty and "accessibility_evidence_class" in fw.columns:
        vc_fw = fw[fw["accessibility_evidence_class"] == "verified_wheelchair"]
        if not vc_fw.empty:
            vc_fg = FeatureGroup(name="Verified Wheelchair Infrastructure (OSM)", show=True)
            folium.GeoJson(
                vc_fw[
                    ["feature_id", "target_type", "name", "surface", "width_m", "wheelchair", "geometry"]
                ],
                style_function=lambda x: {"color": "#0284c7", "weight": 3.5, "opacity": 0.95},
                tooltip=folium.GeoJsonTooltip(
                    fields=["target_type", "name", "surface", "width_m", "wheelchair"],
                    aliases=["Type:", "Name:", "Surface:", "Width (m):", "Wheelchair Verified:"],
                ),
            ).add_to(vc_fg)
            vc_fg.add_to(m)

        bk_fw = fw[fw["accessibility_evidence_class"] == "bicycle_shared_evidence"]
        if not bk_fw.empty:
            bk_fg = FeatureGroup(name="Bicycle & Shared-Path Evidence (Distinct from Wheelchair)", show=True)
            folium.GeoJson(
                bk_fw[
                    ["feature_id", "target_type", "name", "surface", "bicycle", "cycleway", "geometry"]
                ],
                style_function=lambda x: {"color": "#7c3aed", "weight": 2.8, "opacity": 0.85, "dashArray": "5, 3"},
                tooltip=folium.GeoJsonTooltip(
                    fields=["target_type", "name", "surface", "bicycle", "cycleway"],
                    aliases=["Type:", "Name:", "Surface:", "Bicycle Tag:", "Cycleway Tag:"],
                ),
            ).add_to(bk_fg)
            bk_fg.add_to(m)

    # 3. Citywide Stair Barriers (Sampled or Full)
    st = bangkok_layers.get("stairs", gpd.GeoDataFrame())
    if not st.empty:
        st_fg = FeatureGroup(name="Stair Barriers (highway=steps)", show=False)
        folium.GeoJson(
            st[["feature_id", "name", "step_count", "handrail", "ramp", "ramp_bicycle", "wheelchair", "geometry"]],
            style_function=lambda x: {"color": "#dc2626", "weight": 3.5, "opacity": 0.9},
            tooltip=folium.GeoJsonTooltip(
                fields=["name", "step_count", "handrail", "ramp", "ramp_bicycle", "wheelchair"],
                aliases=["Name:", "Steps:", "Handrail:", "Wheelchair Ramp:", "Bicycle Ramp:", "Wheelchair:"],
            ),
        ).add_to(st_fg)
        st_fg.add_to(m)

    # 4. Wheelchair vs. Ambulatory Routing Demonstration Layer (Lumphini Pilot)
    if G_lumphini is not None and G_lumphini.number_of_edges() > 0:
        route_fg = FeatureGroup(name="Wheelchair vs. Ambulatory Routes (Lumphini)", show=True)
        for od in BENCHMARK_OD_PAIRS[:3]:
            res = compute_accessible_route(G_lumphini, od["origin_latlon"], od["dest_latlon"])
            amb = res.get("ambulatory")
            wc = res.get("wheelchair")
            if amb and amb.get("coords_segments"):
                for seg in amb["coords_segments"]:
                    folium.PolyLine(
                        seg,
                        color="#64748b",
                        weight=3,
                        opacity=0.7,
                        dash_array="6, 6",
                        tooltip=f"Ambulatory Route ({od['name']}): {amb['distance_m']}m",
                    ).add_to(route_fg)
            if wc and wc.get("coords_segments"):
                for seg in wc["coords_segments"]:
                    folium.PolyLine(
                        seg,
                        color="#0ea5e9",
                        weight=4.5,
                        opacity=0.95,
                        tooltip=f"Wheelchair Barrier-Free Route ({od['name']}): {wc['distance_m']}m (Detour: {res.get('detour_ratio')}x)",
                    ).add_to(route_fg)
        route_fg.add_to(m)

    LayerControl(collapsed=False).add_to(m)

    legend_html = """
    <div style="
        position: fixed; bottom: 28px; left: 28px; width: 285px;
        background: white; z-index: 9999; font-family: system-ui, sans-serif;
        font-size: 12px; border-radius: 10px; padding: 14px 16px;
        box-shadow: 0 6px 20px rgba(0,0,0,0.18); border: 1px solid #cbd5e1;
    ">
        <div style="font-weight: 700; font-size: 13px; color: #0f172a; margin-bottom: 4px;">
            Bangkok Accessibility Intelligence (50 Districts)
        </div>
        <div style="font-size: 11px; color: #475569; margin-bottom: 8px;">
            District Accessibility Score &amp; Infrastructure Evidence
        </div>
        <div style="margin-bottom: 4px;"><span style="display:inline-block;width:14px;height:10px;background:#059669;margin-right:8px;border-radius:2px;"></span>Grade A (&ge;75): High Accessibility</div>
        <div style="margin-bottom: 4px;"><span style="display:inline-block;width:14px;height:10px;background:#10b981;margin-right:8px;border-radius:2px;"></span>Grade B (60–74): Moderate-High</div>
        <div style="margin-bottom: 4px;"><span style="display:inline-block;width:14px;height:10px;background:#f59e0b;margin-right:8px;border-radius:2px;"></span>Grade C (45–59): Moderate</div>
        <div style="margin-bottom: 4px;"><span style="display:inline-block;width:14px;height:10px;background:#f97316;margin-right:8px;border-radius:2px;"></span>Grade D (30–44): Low / Fragmented</div>
        <div style="margin-bottom: 8px;"><span style="display:inline-block;width:14px;height:10px;background:#e11d48;margin-right:8px;border-radius:2px;"></span>Grade E (&lt;30): Critical Gap</div>
        <hr style="border:none;border-top:1px solid #e2e8f0;margin:6px 0;">
        <div style="margin-bottom: 4px;"><span style="display:inline-block;width:18px;height:4px;background:#0284c7;margin-right:8px;"></span>Verified Wheelchair Path</div>
        <div style="margin-bottom: 4px;"><span style="display:inline-block;width:18px;height:3px;background:#7c3aed;margin-right:8px;"></span>Bicycle / Shared Evidence (Unverified WC)</div>
        <div><span style="display:inline-block;width:18px;height:4px;background:#dc2626;margin-right:8px;"></span>Stairs (Wheelchair Barrier)</div>
    </div>
    """
    getattr(m.get_root(), "html").add_child(Element(legend_html))
    m.save(str(output_html_path))
    logger.info("Saved Bangkok 50-district interactive map to %s", output_html_path)
    return output_html_path


def create_bangkok_choropleth_static_map(
    gdf_scored_districts: gpd.GeoDataFrame,
    output_png_path: Path = Path("reports/figures/bangkok_50_districts_choropleth.png"),
) -> Path:
    """Render a 200 DPI publication static choropleth map of all 50 Bangkok districts."""
    output_png_path.parent.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(1, 2, figsize=(16, 8.5), dpi=200)
    fig.patch.set_facecolor("#f8fafc")

    # Left panel: Accessibility Score (0-100)
    ax1 = axes[0]
    ax1.set_facecolor("#f1f5f9")
    gdf_scored_districts.plot(
        column="accessibility_score",
        ax=ax1,
        cmap="YlGnBu",
        edgecolor="#334155",
        linewidth=0.7,
        legend=True,
        legend_kwds={"label": "Accessibility Intelligence Score (0–100)", "shrink": 0.72},
    )
    ax1.set_title("A. Wheelchair Accessibility Score across 50 Bangkok Districts", fontsize=12, fontweight="bold", pad=10)
    ax1.set_xlabel("Longitude (°E)", fontsize=9)
    ax1.set_ylabel("Latitude (°N)", fontsize=9)
    ax1.grid(True, linestyle=":", alpha=0.4)

    # Annotate top 5 districts on left panel
    for _, row in gdf_scored_districts.head(5).iterrows():
        c = row.geometry.representative_point()
        ax1.annotate(
            f"#{int(row['accessibility_rank'])} {row['district_name_en']}",
            xy=(c.x, c.y),
            fontsize=7,
            fontweight="bold",
            color="#0f172a",
            bbox={"boxstyle": "round,pad=0.18", "facecolor": "white", "alpha": 0.8, "edgecolor": "#94a3b8"},
        )

    # Right panel: Data Completeness / Confidence Index (0-100)
    ax2 = axes[1]
    ax2.set_facecolor("#f1f5f9")
    gdf_scored_districts.plot(
        column="data_confidence_score",
        ax=ax2,
        cmap="PuBuGn",
        edgecolor="#334155",
        linewidth=0.7,
        legend=True,
        legend_kwds={"label": "OSM Data Completeness & Confidence Index (0–100)", "shrink": 0.72},
    )
    ax2.set_title("B. Data Completeness Confidence Index (Separating Unknowns)", fontsize=12, fontweight="bold", pad=10)
    ax2.set_xlabel("Longitude (°E)", fontsize=9)
    ax2.set_ylabel("Latitude (°N)", fontsize=9)
    ax2.grid(True, linestyle=":", alpha=0.4)

    plt.suptitle(
        "Bangkok Sidewalk Accessibility Intelligence — All 50 Administrative Districts (Khet)",
        fontsize=14,
        fontweight="bold",
        y=0.98,
    )
    plt.tight_layout(rect=[0, 0.02, 1, 0.95])
    plt.savefig(output_png_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    logger.info("Saved static 50-district choropleth map to %s", output_png_path)
    return output_png_path
