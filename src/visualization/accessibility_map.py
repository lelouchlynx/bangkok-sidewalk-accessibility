"""
Accessibility Map Visualization Module.

Generates interactive Folium maps and publication-ready static figures
visualizing the Lumphini pilot area pedestrian network, sidewalks, crossings,
and accessibility barriers (e.g., stairs).
"""

from __future__ import annotations

import html
import logging
from pathlib import Path
from typing import Dict, Optional

import folium
from folium import Element, FeatureGroup, LayerControl
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from shapely.geometry import Point, LineString

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def create_interactive_map(
    processed_osm_dir: Path = Path("data/processed/osm"),
    output_html_path: Path = Path("reports/figures/lumphini_pedestrian_network_map.html"),
) -> Path:
    """Generate an interactive Folium map representing Lumphini pedestrian infrastructure."""
    output_html_path.parent.mkdir(parents=True, exist_ok=True)

    boundary_path = processed_osm_dir / "lumphini_boundary.geojson"
    footways_path = processed_osm_dir / "lumphini_footways.geojson"
    crossings_path = processed_osm_dir / "lumphini_crossings.geojson"
    stairs_path = processed_osm_dir / "lumphini_stairs.geojson"
    roads_path = processed_osm_dir / "lumphini_roads_sidewalk_attributes.geojson"

    gdf_boundary = gpd.read_file(boundary_path) if boundary_path.exists() else gpd.GeoDataFrame()
    gdf_footways = gpd.read_file(footways_path) if footways_path.exists() else gpd.GeoDataFrame()
    gdf_crossings = gpd.read_file(crossings_path) if crossings_path.exists() else gpd.GeoDataFrame()
    gdf_stairs = gpd.read_file(stairs_path) if stairs_path.exists() else gpd.GeoDataFrame()
    gdf_roads = gpd.read_file(roads_path) if roads_path.exists() else gpd.GeoDataFrame()

    # Center map on Lumphini
    if not gdf_boundary.empty:
        bounds = gdf_boundary.total_bounds  # minx, miny, maxx, maxy
        center_lat = (bounds[1] + bounds[3]) / 2.0
        center_lon = (bounds[0] + bounds[2]) / 2.0
    else:
        center_lat, center_lon = 13.7314, 100.5418

    m = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=15,
        tiles=None,
        control_scale=True,
    )

    # Base Tile Layer 1: Esri World Street Map (Keyless, no watermark on file://)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
        name="Esri World Street Map",
        attr="Tiles &copy; Esri &mdash; Source: Esri, DeLorme, NAVTEQ, USGS, Intermap, iPC, NRCAN, Esri Japan, METI, Esri China, Esri (Thailand), TomTom",
        max_zoom=19,
        control=True,
    ).add_to(m)

    # Base Tile Layer 2: Esri Light Gray Canvas (Clean Light)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        name="Esri Light Gray Canvas",
        attr="Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ",
        max_zoom=16,
        control=True,
    ).add_to(m)

    # Base Tile Layer 3: Esri World Imagery (Satellite)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        name="Esri World Imagery (Satellite)",
        attr="Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics",
        max_zoom=19,
        control=True,
    ).add_to(m)


    # 1. Boundary Layer
    if not gdf_boundary.empty:
        boundary_fg = FeatureGroup(name="Lumphini Boundary", show=True)
        folium.GeoJson(
            gdf_boundary,
            style_function=lambda x: {
                "color": "#1e293b",
                "weight": 2.5,
                "dashArray": "6, 6",
                "fillColor": "#3b82f6",
                "fillOpacity": 0.04,
            },
            tooltip="Khwaeng Lumphini Boundary",
        ).add_to(boundary_fg)
        boundary_fg.add_to(m)

    # 2. Road Network with Sidewalk Attribute Inference Layer
    if not gdf_roads.empty:
        roads_fg = FeatureGroup(name="Roads: Sidewalk Status (OSM)", show=False)

        def road_styler(feature):
            status = feature["properties"].get("sidewalk_exists", "unknown")
            if status == "yes":
                return {"color": "#10b981", "weight": 3, "opacity": 0.8}
            elif status == "no":
                return {"color": "#ef4444", "weight": 2.5, "opacity": 0.8}
            else:
                return {"color": "#94a3b8", "weight": 1.5, "opacity": 0.5, "dashArray": "4, 4"}

        folium.GeoJson(
            gdf_roads,
            style_function=road_styler,
            tooltip=folium.GeoJsonTooltip(
                fields=["name", "name_en", "highway", "sidewalk_exists", "sidewalk_evidence", "sidewalk_sides", "lanes"],
                aliases=["Name (TH):", "Name (EN):", "Type:", "Sidewalk Exists:", "Evidence Source:", "Side(s):", "Lanes:"],
                localize=True,
            ),
        ).add_to(roads_fg)
        roads_fg.add_to(m)

    # 3. Dedicated Sidewalks & Footways Layer
    if not gdf_footways.empty:
        footways_fg = FeatureGroup(name="Dedicated Sidewalks & Footways", show=True)

        def footway_styler(feature):
            target_type = feature["properties"].get("target_type", "footway")
            surface = str(feature["properties"].get("surface", "unknown")).lower()
            if target_type == "sidewalk":
                return {"color": "#0284c7", "weight": 3.5, "opacity": 0.9}
            elif target_type == "pedestrian_mall":
                return {"color": "#8b5cf6", "weight": 4, "opacity": 0.85}
            elif "paving_stones" in surface or "concrete" in surface:
                return {"color": "#06b6d4", "weight": 3, "opacity": 0.85}
            else:
                return {"color": "#14b8a6", "weight": 2.5, "opacity": 0.8}

        folium.GeoJson(
            gdf_footways,
            style_function=footway_styler,
            tooltip=folium.GeoJsonTooltip(
                fields=["target_type", "name", "name_en", "surface", "width_m", "tactile_paving", "wheelchair"],
                aliases=["Type:", "Name (TH):", "Name (EN):", "Surface:", "Width (m):", "Tactile Paving:", "Wheelchair:"],
                localize=True,
            ),
        ).add_to(footways_fg)
        footways_fg.add_to(m)

    # 4. Stairs / Steps Layer (Critical Accessibility Barrier)
    if not gdf_stairs.empty:
        stairs_fg = FeatureGroup(name="Stairs / Steps (Barriers)", show=True)
        folium.GeoJson(
            gdf_stairs,
            style_function=lambda x: {
                "color": "#dc2626",
                "weight": 5,
                "opacity": 0.95,
            },
            tooltip=folium.GeoJsonTooltip(
                fields=["target_type", "name", "step_count", "handrail", "ramp", "wheelchair"],
                aliases=["Type:", "Name:", "Steps Count:", "Handrail:", "Ramp:", "Wheelchair Accessible:"],
                localize=True,
            ),
        ).add_to(stairs_fg)
        stairs_fg.add_to(m)

    # 5. Pedestrian Crossings Layer
    if not gdf_crossings.empty:
        crossings_fg = FeatureGroup(name="Pedestrian Crossings", show=True)
        for _, row in gdf_crossings.iterrows():
            geom = row.geometry
            if geom is None:
                continue

            # Determine point location
            if geom.geom_type == "Point":
                lat, lon = geom.y, geom.x
            else:
                centroid = geom.centroid
                lat, lon = centroid.y, centroid.x

            signals = str(row.get("traffic_signals", "unknown")).lower()
            crossing_type = str(row.get("crossing_type", "unknown"))

            if signals == "yes":
                color = "#2563eb"  # Bright Blue
                fill_color = "#60a5fa"
                radius = 5
            elif crossing_type in ("zebra", "marked"):
                color = "#f59e0b"  # Amber
                fill_color = "#fcd34d"
                radius = 4
            else:
                color = "#64748b"  # Slate
                fill_color = "#cbd5e1"
                radius = 3

            popup_html = f"""
            <div style="font-family: sans-serif; font-size: 12px; min-width: 150px;">
                <b>Pedestrian Crossing</b><br>
                Type: <b>{html.escape(crossing_type)}</b><br>
                Signals: <b>{html.escape(signals)}</b><br>
                Tactile: <b>{html.escape(str(row.get('tactile_paving', 'unknown')))}</b><br>
                Kerb: <b>{html.escape(str(row.get('kerb', 'unknown')))}</b>
            </div>
            """

            folium.CircleMarker(
                location=[lat, lon],
                radius=radius,
                color=color,
                weight=2,
                fill=True,
                fill_color=fill_color,
                fill_opacity=0.9,
                popup=folium.Popup(popup_html, max_width=250),
            ).add_to(crossings_fg)

        crossings_fg.add_to(m)

    # Layer Control
    LayerControl(collapsed=False).add_to(m)

    # Custom Floating Legend
    legend_html = """
    <div style="
        position: fixed; 
        bottom: 30px; 
        left: 30px; 
        width: 250px; 
        height: auto; 
        background-color: white; 
        z-index: 9999; 
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
        font-size: 12px; 
        border-radius: 8px; 
        padding: 12px 16px; 
        box-shadow: 0 4px 14px rgba(0,0,0,0.15);
        border: 1px solid #e2e8f0;
    ">
        <h4 style="margin: 0 0 8px 0; font-size: 13px; font-weight: 700; color: #0f172a;">
            Bangkok Sidewalk Intelligence
        </h4>
        <div style="font-size: 11px; color: #64748b; margin-bottom: 8px;">Pilot: Khwaeng Lumphini (OSM)</div>
        <div style="display: flex; align-items: center; margin-bottom: 5px;">
            <span style="display: inline-block; width: 18px; height: 4px; background-color: #0284c7; margin-right: 8px; border-radius: 2px;"></span>
            <span>Sidewalk / Footway</span>
        </div>
        <div style="display: flex; align-items: center; margin-bottom: 5px;">
            <span style="display: inline-block; width: 18px; height: 5px; background-color: #dc2626; margin-right: 8px; border-radius: 2px;"></span>
            <span><b>Stairs (Barrier)</b></span>
        </div>
        <div style="display: flex; align-items: center; margin-bottom: 5px;">
            <span style="display: inline-block; width: 10px; height: 10px; border-radius: 50%; background-color: #2563eb; margin-right: 12px;"></span>
            <span>Signalized Crossing</span>
        </div>
        <div style="display: flex; align-items: center; margin-bottom: 5px;">
            <span style="display: inline-block; width: 10px; height: 10px; border-radius: 50%; background-color: #f59e0b; margin-right: 12px;"></span>
            <span>Marked Crossing / Zebra</span>
        </div>
        <div style="display: flex; align-items: center; margin-bottom: 5px;">
            <span style="display: inline-block; width: 18px; height: 3px; background-color: #10b981; margin-right: 8px;"></span>
            <span>Road with Sidewalk Tagged</span>
        </div>
        <div style="display: flex; align-items: center;">
            <span style="display: inline-block; width: 18px; height: 3px; background-color: #94a3b8; border-top: 1px dashed #64748b; margin-right: 8px;"></span>
            <span style="color: #64748b;">Road: Sidewalk Unknown</span>
        </div>
    </div>
    """
    getattr(m.get_root(), "html").add_child(Element(legend_html))

    m.save(str(output_html_path))
    logger.info("Saved interactive Folium map to %s", output_html_path)
    return output_html_path


def create_static_map(
    processed_osm_dir: Path = Path("data/processed/osm"),
    output_png_path: Path = Path("reports/figures/lumphini_pedestrian_network_map.png"),
) -> Path:
    """Generate high-resolution publication-quality overview map of Lumphini pilot area."""
    output_png_path.parent.mkdir(parents=True, exist_ok=True)

    boundary_path = processed_osm_dir / "lumphini_boundary.geojson"
    footways_path = processed_osm_dir / "lumphini_footways.geojson"
    crossings_path = processed_osm_dir / "lumphini_crossings.geojson"
    stairs_path = processed_osm_dir / "lumphini_stairs.geojson"
    roads_path = processed_osm_dir / "lumphini_roads_sidewalk_attributes.geojson"

    gdf_boundary = gpd.read_file(boundary_path) if boundary_path.exists() else gpd.GeoDataFrame()
    gdf_footways = gpd.read_file(footways_path) if footways_path.exists() else gpd.GeoDataFrame()
    gdf_crossings = gpd.read_file(crossings_path) if crossings_path.exists() else gpd.GeoDataFrame()
    gdf_stairs = gpd.read_file(stairs_path) if stairs_path.exists() else gpd.GeoDataFrame()
    gdf_roads = gpd.read_file(roads_path) if roads_path.exists() else gpd.GeoDataFrame()

    fig, ax = plt.subplots(figsize=(12, 11), dpi=200)
    fig.patch.set_facecolor("#f8fafc")
    ax.set_facecolor("#f1f5f9")

    # 1. Plot Boundary
    if not gdf_boundary.empty:
        gdf_boundary.plot(ax=ax, color="#e2e8f0", edgecolor="#334155", linewidth=2.0, linestyle="--", alpha=0.6, zorder=1)

    # 2. Plot Roads (Background)
    if not gdf_roads.empty:
        gdf_roads.plot(ax=ax, color="#cbd5e1", linewidth=0.8, alpha=0.7, zorder=2)

    # 3. Plot Dedicated Footways & Sidewalks
    if not gdf_footways.empty:
        gdf_footways.plot(ax=ax, color="#0284c7", linewidth=1.8, alpha=0.9, zorder=3, label="Sidewalk / Footway")

    # 4. Plot Stairs (Barriers)
    if not gdf_stairs.empty:
        gdf_stairs.plot(ax=ax, color="#dc2626", linewidth=3.2, alpha=1.0, zorder=5, label="Stairs (Barrier)")

    # 5. Plot Crossings
    if not gdf_crossings.empty:
        # Separate signalized vs marked
        signalized = gdf_crossings[gdf_crossings["traffic_signals"] == "yes"]
        other_crossings = gdf_crossings[gdf_crossings["traffic_signals"] != "yes"]

        if not other_crossings.empty:
            other_crossings.plot(ax=ax, color="#f59e0b", markersize=20, marker="o", alpha=0.8, zorder=4, label="Crossing (Marked/Other)")
        if not signalized.empty:
            signalized.plot(ax=ax, color="#2563eb", markersize=32, marker="s", alpha=0.9, zorder=6, label="Crossing (Signalized)")

    ax.set_title(
        "Bangkok Sidewalk Accessibility Intelligence — Phase 2 MVP\nOpenStreetMap Pedestrian Infrastructure: Khwaeng Lumphini",
        fontsize=14,
        fontweight="bold",
        pad=15,
        color="#0f172a",
    )
    ax.set_xlabel("Longitude (°E)", fontsize=10, labelpad=8, color="#475569")
    ax.set_ylabel("Latitude (°N)", fontsize=10, labelpad=8, color="#475569")
    ax.grid(True, linestyle=":", alpha=0.5, color="#94a3b8")

    # Clean Custom Legend
    from matplotlib.lines import Line2D
    legend_elements = [
        Line2D([0], [0], color="#0284c7", lw=2.5, label="Sidewalk / Footway"),
        Line2D([0], [0], color="#dc2626", lw=3.5, label="Stairs / Steps (Barrier)"),
        Line2D([0], [0], marker="s", color="w", markerfacecolor="#2563eb", markersize=9, label="Crossing (Signalized)"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#f59e0b", markersize=8, label="Crossing (Marked / Other)"),
        mpatches.Patch(facecolor="#e2e8f0", edgecolor="#334155", linestyle="--", label="Lumphini Boundary"),
        Line2D([0], [0], color="#cbd5e1", lw=1.2, label="Road Network"),
    ]

    ax.legend(
        handles=legend_elements,
        loc="upper left",
        frameon=True,
        facecolor="white",
        edgecolor="#cbd5e1",
        fontsize=9,
        title="Infrastructure Target",
        title_fontsize=10,
    )

    # Footnote
    plt.annotate(
        "Source: OpenStreetMap (ODbL) via Overpass API | Pilot Area: Lumphini, Bangkok | Date: September 2026",
        xy=(0.02, 0.02),
        xycoords="figure fraction",
        fontsize=8,
        color="#64748b",
    )

    plt.tight_layout()
    plt.savefig(output_png_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    logger.info("Saved static map figure to %s", output_png_path)
    return output_png_path


def generate_all_maps(
    processed_osm_dir: Path = Path("data/processed/osm"),
    figures_dir: Path = Path("reports/figures"),
) -> Dict[str, Path]:
    """Generate both interactive and static maps."""
    interactive_path = create_interactive_map(
        processed_osm_dir=processed_osm_dir,
        output_html_path=figures_dir / "lumphini_pedestrian_network_map.html",
    )
    static_path = create_static_map(
        processed_osm_dir=processed_osm_dir,
        output_png_path=figures_dir / "lumphini_pedestrian_network_map.png",
    )
    return {
        "interactive_map": interactive_path,
        "static_map": static_path,
    }


if __name__ == "__main__":
    generate_all_maps()
