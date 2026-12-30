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


def _explorer_tier_color(score: float) -> str:
    """Exact 4-tier colorblind-safe palette used in the Bangkok Sidewalk Accessibility Explorer."""
    if score >= 60.0:
        return "#0369a1"  # Higher relative access (60-75)
    if score >= 50.0:
        return "#7dd3fc"  # Moderate (50-59)
    if score >= 45.0:
        return "#fbbf24"  # Limited (45-49)
    return "#be123c"      # Major gaps (<45)


def _coverage_tier_color(conf: float) -> str:
    """3-tier Map Data Coverage palette complementing the Explorer score colors."""
    if conf >= 70.0:
        return "#0f766e"  # High coverage (>=70%)
    if conf >= 45.0:
        return "#5eead4"  # Moderate coverage (45-69%)
    return "#cbd5e1"      # Sparse data (<45%)


def create_bangkok_choropleth_static_map(
    gdf_scored_districts: gpd.GeoDataFrame,
    output_png_path: Path = Path("reports/figures/bangkok_50_districts_choropleth.png"),
) -> Path:
    """Render a 240 DPI publication choropleth matching the Explorer 4-tier palette."""
    output_png_path.parent.mkdir(parents=True, exist_ok=True)
    df = gdf_scored_districts.to_crs("EPSG:4326").copy()
    scores = df["accessibility_score"].astype(float)
    confs = df["data_confidence_score"].astype(float)
    df["_score_color"] = scores.apply(_explorer_tier_color)
    df["_cov_color"] = confs.apply(_coverage_tier_color)

    fig, axes = plt.subplots(1, 2, figsize=(16, 8.6), dpi=240)
    fig.patch.set_facecolor("#f8fafc")

    # Left panel: Area Condition Score (4-tier Explorer palette)
    ax1 = axes[0]
    ax1.set_facecolor("#f8fafc")
    df.plot(ax=ax1, color=df["_score_color"], edgecolor="#ffffff", linewidth=0.9)
    ax1.set_axis_off()
    ax1.set_title(
        "Area Condition Score (0–100, Bike-Isolated)",
        fontsize=12.5,
        fontweight="bold",
        color="#0f172a",
        loc="left",
        pad=10,
    )

    c_high = int((scores >= 60.0).sum())
    c_mod = int(((scores >= 50.0) & (scores < 60.0)).sum())
    c_lim = int(((scores >= 45.0) & (scores < 50.0)).sum())
    c_maj = int((scores < 45.0).sum())
    score_patches = [
        mpatches.Patch(color="#0369a1", label=f"Higher 60–75 ({c_high} districts)"),
        mpatches.Patch(color="#7dd3fc", label=f"Moderate 50–59 ({c_mod} districts)"),
        mpatches.Patch(color="#fbbf24", label=f"Limited 45–49 ({c_lim} districts)"),
        mpatches.Patch(color="#be123c", label=f"Major gaps <45 ({c_maj} districts)"),
    ]
    leg1 = ax1.legend(
        handles=score_patches,
        loc="lower left",
        frameon=True,
        facecolor="#ffffff",
        edgecolor="#cbd5e1",
        fontsize=8.5,
        borderpad=0.65,
    )
    leg1.get_frame().set_linewidth(0.8)

    # Non-overlapping leader callouts for Top 3 and Bottom 2 districts
    callouts = {
        "Samphanthawong": (-90, -48, "#0369a1"),
        "Phra Nakhon": (-98, -10, "#0369a1"),
        "Bang Rak": (-88, -82, "#0369a1"),
        "Lat Phrao": (55, 42, "#be123c"),
        "Khlong Sam Wa": (28, 34, "#be123c"),
    }
    by_name = df.set_index("district_name_en")
    for dname, (dx, dy, edge_c) in callouts.items():
        if dname not in by_name.index:
            continue
        row = by_name.loc[dname]
        if isinstance(row, gpd.GeoDataFrame):
            row = row.iloc[0]
        pt = row.geometry.representative_point()
        sc = float(row["accessibility_score"])
        rk = int(row["accessibility_rank"])
        ax1.annotate(
            f"#{rk} {dname} ({sc:.1f})",
            xy=(pt.x, pt.y),
            xytext=(dx, dy),
            textcoords="offset points",
            fontsize=7.8,
            fontweight="bold",
            color="#0f172a",
            bbox={"boxstyle": "round,pad=0.28", "facecolor": "#ffffff", "edgecolor": edge_c, "linewidth": 0.9, "alpha": 0.95},
            arrowprops={"arrowstyle": "-", "color": edge_c, "lw": 0.9, "shrinkA": 2, "shrinkB": 2},
        )

    # Right panel: Map Data Coverage (0-100%)
    ax2 = axes[1]
    ax2.set_facecolor("#f8fafc")
    df.plot(ax=ax2, color=df["_cov_color"], edgecolor="#ffffff", linewidth=0.9)
    ax2.set_axis_off()
    r_val = float(scores.corr(confs)) if len(df) >= 2 else 0.0
    ax2.set_title(
        f"Map Data Coverage (0–100%) · Pearson r = {r_val:.2f}",
        fontsize=12.5,
        fontweight="bold",
        color="#0f172a",
        loc="left",
        pad=10,
    )

    cov_high = int((confs >= 70.0).sum())
    cov_mod = int(((confs >= 45.0) & (confs < 70.0)).sum())
    cov_sparse = int((confs < 45.0).sum())
    cov_patches = [
        mpatches.Patch(color="#0f766e", label=f"High ≥70% ({cov_high} districts)"),
        mpatches.Patch(color="#5eead4", label=f"Moderate 45–69% ({cov_mod} districts)"),
        mpatches.Patch(color="#cbd5e1", label=f"Sparse <45% — needs survey ({cov_sparse} districts)"),
    ]
    leg2 = ax2.legend(
        handles=cov_patches,
        loc="lower left",
        frameon=True,
        facecolor="#ffffff",
        edgecolor="#cbd5e1",
        fontsize=8.5,
        borderpad=0.65,
    )
    leg2.get_frame().set_linewidth(0.8)

    fig.suptitle(
        "Bangkok Sidewalk Accessibility Explorer — 50-District Overview",
        fontsize=16,
        fontweight="bold",
        color="#0f172a",
        x=0.04,
        y=0.96,
        ha="left",
    )
    fig.text(
        0.04,
        0.922,
        "Paired condition score and OpenStreetMap coverage help distinguish mapped barriers from under-mapped outer districts.",
        fontsize=10.5,
        color="#475569",
    )
    fig.text(
        0.04,
        0.025,
        "Advisory condition overview, not a route guarantee · Data: © OpenStreetMap contributors (ODbL), BMA Traffy Fondue Public API, Street-Photo CV",
        fontsize=8.5,
        color="#64748b",
    )
    plt.tight_layout(rect=[0.02, 0.045, 0.99, 0.905])
    plt.savefig(output_png_path, dpi=240, facecolor="#f8fafc", bbox_inches="tight")
    plt.close(fig)
    logger.info("Saved static 50-district choropleth map to %s", output_png_path)
    return output_png_path


def create_bangkok_explorer_hero_card(
    gdf_scored_districts: gpd.GeoDataFrame,
    bangkok_layers: Dict[str, gpd.GeoDataFrame],
    eval_summary: Dict[str, Any],
    error_audit: Dict[str, Any],
    output_png_path: Path = Path("reports/figures/bangkok_portfolio_hero.png"),
) -> Path:
    """
    Generate a 1600x840 (1.91:1 OpenGraph / README hero) editorial card showcasing
    real Bangkok 50-district data and the Bangkok Sidewalk Accessibility Explorer.
    """
    output_png_path.parent.mkdir(parents=True, exist_ok=True)
    df = gdf_scored_districts.to_crs("EPSG:4326").copy()
    df["_score_color"] = df["accessibility_score"].astype(float).apply(_explorer_tier_color)

    fig = plt.figure(figsize=(8.0, 4.2), dpi=200)
    fig.patch.set_facecolor("#f8fafc")

    # Left dark navy accent rail
    rail = mpatches.Rectangle((0.0, 0.0), 0.008, 1.0, transform=fig.transFigure, facecolor="#0369a1", edgecolor="none")
    fig.patches.append(rail)

    # Real KPI values from processed data (zero hardcoded numeric fallbacks)
    total_fw_km_raw = eval_summary.get("total_footway_length_km")
    verified_km_raw = eval_summary.get("verified_wheelchair_km")
    bike_km_raw = eval_summary.get("bicycle_shared_evidence_km")
    miss_map = error_audit.get("raw_osm_missingness_pct") or error_audit.get("attribute_missingness_pct") or {}
    width_miss_raw = miss_map.get("footway_width_unknown_pct")

    total_fw_km = float(total_fw_km_raw) if total_fw_km_raw is not None else None
    verified_km = float(verified_km_raw) if verified_km_raw is not None else None
    bike_km = float(bike_km_raw) if bike_km_raw is not None else None
    width_miss_pct = float(width_miss_raw) if width_miss_raw is not None else None
    verified_pct = (verified_km / total_fw_km * 100.0) if (verified_km is not None and total_fw_km and total_fw_km > 0) else None

    # Read deduplicated barrier count from SQLite if present, otherwise sum known sources
    from src.network.multimodal_router import DEFAULT_OBSTACLES_SQLITE_PATH, count_obstacles_sqlite

    obs_counts = count_obstacles_sqlite(DEFAULT_OBSTACLES_SQLITE_PATH)
    if obs_counts["total"] > 0:
        barriers_total = obs_counts["total"]
    else:
        traffy_n = int((eval_summary.get("traffy_summary") or {}).get("total_obstacles") or 0)
        barriers_total = traffy_n + int(eval_summary.get("total_stair_segments") or 0) + int(eval_summary.get("sub_1_50m_barriers_detected") or 0)

    # Left column typography & KPI tiles
    fig.text(0.042, 0.875, "50 BANGKOK DISTRICTS  ·  WALKING, WHEELCHAIR & CYCLING SUPPORT", fontsize=6.4, fontweight="bold", color="#0369a1")
    fig.text(0.042, 0.725, "Bangkok Sidewalk\nAccessibility Explorer", fontsize=19.5, fontweight="bold", color="#0f172a", linespacing=1.12)
    fig.text(
        0.042,
        0.585,
        "Understand walking, wheelchair & cycling conditions, spot mapped\nand reported barriers — advisory only, not a route guarantee.",
        fontsize=8.1,
        color="#475569",
        linespacing=1.42,
    )

    # 4-step journey chips
    steps = [("1", "Explore"), ("2", "Conditions"), ("3", "Barriers"), ("4", "Compare")]
    chip_x = 0.042
    for num, lbl in steps:
        chip_w = 0.088 if len(lbl) <= 8 else 0.098
        bg = mpatches.FancyBboxPatch(
            (chip_x, 0.478), chip_w, 0.062,
            boxstyle="round,pad=0.004,rounding_size=0.015",
            transform=fig.transFigure,
            facecolor="#e0f2fe" if num == "1" else "#ffffff",
            edgecolor="#0369a1" if num == "1" else "#cbd5e1",
            linewidth=0.75,
        )
        fig.patches.append(bg)
        fig.text(chip_x + chip_w / 2, 0.509, f"{num} {lbl}", fontsize=6.3, fontweight="bold", color="#075985" if num == "1" else "#334155", ha="center", va="center")
        chip_x += chip_w + 0.016

    # 4 KPI metric tiles (2x2 grid)
    ver_val = f"{verified_km:.1f} km" if verified_km is not None else "N/A"
    ver_sub = f"Verified WC ({verified_pct:.1f}%)" if verified_pct is not None else "Verified WC paths"
    miss_val = f"{width_miss_pct:.1f}%" if width_miss_pct is not None else "N/A"
    bike_val = f"{round(bike_km):,} km" if bike_km is not None else "N/A"
    kpis = [
        (0.042, 0.255, ver_val, ver_sub, "#059669"),
        (0.252, 0.255, miss_val, "Raw OSM missing width", "#be123c"),
        (0.042, 0.085, f"{barriers_total:,}", "Mapped & reported barriers", "#d97706"),
        (0.252, 0.085, bike_val, "Bike / shared (isolated)", "#ea580c"),
    ]
    for kx, ky, val, sub, accent in kpis:
        card = mpatches.FancyBboxPatch(
            (kx, ky), 0.194, 0.135,
            boxstyle="round,pad=0.003,rounding_size=0.014",
            transform=fig.transFigure,
            facecolor="#ffffff",
            edgecolor="#e2e8f0",
            linewidth=0.8,
        )
        fig.patches.append(card)
        bar = mpatches.Rectangle((kx, ky + 0.025), 0.005, 0.085, transform=fig.transFigure, facecolor=accent, edgecolor="none")
        fig.patches.append(bar)
        fig.text(kx + 0.016, ky + 0.082, val, fontsize=11.5, fontweight="bold", color="#0f172a", va="center")
        fig.text(kx + 0.016, ky + 0.032, sub, fontsize=6.1, color="#475569", va="center")

    # Right column: subtle map card with real 50-district choropleth + verified paths
    map_bg = mpatches.FancyBboxPatch(
        (0.478, 0.065), 0.492, 0.87,
        boxstyle="round,pad=0.004,rounding_size=0.018",
        transform=fig.transFigure,
        facecolor="#ffffff",
        edgecolor="#e2e8f0",
        linewidth=0.9,
        zorder=0,
    )
    fig.patches.append(map_bg)

    ax_map = fig.add_axes([0.488, 0.155, 0.472, 0.755], zorder=2)
    ax_map.set_facecolor("#ffffff")
    df.plot(ax=ax_map, color=df["_score_color"], edgecolor="#ffffff", linewidth=0.55)

    fw = bangkok_layers.get("footways")
    if fw is not None and not fw.empty and "accessibility_evidence_class" in fw.columns:
        vc = fw[fw["accessibility_evidence_class"] == "verified_wheelchair"]
        if not vc.empty:
            vc.to_crs("EPSG:4326").plot(ax=ax_map, color="#059669", linewidth=1.15, alpha=0.9)

    ax_map.set_axis_off()

    # Inline compact legend along bottom of map card (generous spacing, no overlap)
    leg_items = [
        ("#0369a1", "Higher 60–75", 0.095),
        ("#7dd3fc", "Moderate 50–59", 0.109),
        ("#fbbf24", "Limited 45–49", 0.102),
        ("#be123c", "Major <45", 0.082),
        ("#059669", "Verified path", 0.085),
    ]
    lx = 0.494
    for color, lbl, step_w in leg_items:
        dot = mpatches.Rectangle((lx, 0.097), 0.011, 0.018, transform=fig.transFigure, facecolor=color, edgecolor="none", zorder=3)
        fig.patches.append(dot)
        fig.text(lx + 0.014, 0.106, lbl, fontsize=5.15, color="#334155", va="center", zorder=3)
        lx += step_w

    fig.text(0.97, 0.028, "© OpenStreetMap (ODbL) · BMA Traffy Fondue · Street-Photo CV", fontsize=5.2, color="#64748b", ha="right")

    plt.savefig(output_png_path, dpi=200, facecolor="#f8fafc")
    plt.close(fig)
    logger.info("Saved Explorer hero card to %s", output_png_path)
    return output_png_path
