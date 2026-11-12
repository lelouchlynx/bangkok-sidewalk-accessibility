#!/usr/bin/env python3
"""
Reproducible OSM Extraction Pipeline CLI for Lumphini Pilot Area.

Phase 2 MVP of Bangkok Sidewalk Accessibility Intelligence.

Usage:
    python scripts/run_osm_extraction.py [--skip-download] [--config PATH]
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import geopandas as gpd
import pandas as pd

from src.data.download import download_lumphini_osm
from src.data.ingest import process_lumphini_osm
from src.visualization.accessibility_map import generate_all_maps

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("Phase2Pipeline")


def print_statistical_audit(processed_dir: Path) -> None:
    """Compute and print comprehensive statistics for Lumphini pedestrian data."""
    footways_path = processed_dir / "lumphini_footways.geojson"
    crossings_path = processed_dir / "lumphini_crossings.geojson"
    stairs_path = processed_dir / "lumphini_stairs.geojson"
    roads_path = processed_dir / "lumphini_roads_sidewalk_attributes.geojson"

    gdf_footways = gpd.read_file(footways_path) if footways_path.exists() else gpd.GeoDataFrame()
    gdf_crossings = gpd.read_file(crossings_path) if crossings_path.exists() else gpd.GeoDataFrame()
    gdf_stairs = gpd.read_file(stairs_path) if stairs_path.exists() else gpd.GeoDataFrame()
    gdf_roads = gpd.read_file(roads_path) if roads_path.exists() else gpd.GeoDataFrame()

    # Reproject to UTM zone 47N (EPSG:32647) for accurate metric lengths in Bangkok
    gdf_footways_utm = gdf_footways.to_crs(epsg=32647) if not gdf_footways.empty else gdf_footways
    gdf_roads_utm = gdf_roads.to_crs(epsg=32647) if not gdf_roads.empty else gdf_roads

    total_footway_len_km = (gdf_footways_utm.length.sum() / 1000.0) if not gdf_footways_utm.empty else 0.0
    total_road_len_km = (gdf_roads_utm.length.sum() / 1000.0) if not gdf_roads_utm.empty else 0.0

    print("\n" + "=" * 70)
    print(" BANGKOK SIDEWALK ACCESSIBILITY INTELLIGENCE — PHASE 2 AUDIT ")
    print(" Pilot Area: Khwaeng Lumphini, Pathum Wan District, Bangkok ")
    print("=" * 70)

    print("\n[1] DEDICATED PEDESTRIAN INFRASTRUCTURE:")
    print(f"  • Total Footway/Sidewalk Segments: {len(gdf_footways)}")
    print(f"  • Total Footway Length:            {total_footway_len_km:.2f} km")
    if not gdf_footways.empty and "surface" in gdf_footways.columns:
        print("  • Surface Types:")
        for surf, count in gdf_footways["surface"].value_counts().head(6).items():
            print(f"      - {surf}: {count} segments")

    print("\n[2] ACCESSIBILITY BARRIERS (STAIRS):")
    print(f"  • Total Stair / Step Segments:     {len(gdf_stairs)}")
    if not gdf_stairs.empty and "handrail" in gdf_stairs.columns:
        print(f"  • Stairs with Handrail mapped:     {sum(gdf_stairs['handrail'] == 'yes')}")
        print(f"  • Stairs with Wheelchair Ramp:     {sum(gdf_stairs['ramp'] == 'yes')}")

    print("\n[3] PEDESTRIAN CROSSINGS:")
    print(f"  • Total Crossings (Nodes + Ways):  {len(gdf_crossings)}")
    if not gdf_crossings.empty and "traffic_signals" in gdf_crossings.columns:
        sig_count = sum(gdf_crossings["traffic_signals"] == "yes")
        print(f"  • Signalized Crossings:            {sig_count} ({sig_count / len(gdf_crossings) * 100:.1f}%)")
        marked_count = sum(gdf_crossings["crossing_type"].isin(["marked", "zebra"]))
        print(f"  • Marked / Zebra Crossings:        {marked_count} ({marked_count / len(gdf_crossings) * 100:.1f}%)")
        tactile_count = sum(gdf_crossings["tactile_paving"] == "yes")
        print(f"  • Crossings with Tactile Paving:   {tactile_count}")

    print("\n[4] ROAD NETWORK SIDEWALK ATTRIBUTE STATUS (OSM):")
    print(f"  • Total Road Segments Mapped:      {len(gdf_roads)}")
    print(f"  • Total Road Centerline Length:    {total_road_len_km:.2f} km")
    if not gdf_roads.empty and "sidewalk_exists" in gdf_roads.columns:
        counts = gdf_roads["sidewalk_exists"].value_counts()
        for status in ["yes", "no", "unknown"]:
            c = counts.get(status, 0)
            pct = (c / len(gdf_roads)) * 100 if len(gdf_roads) > 0 else 0
            print(f"  • Sidewalk Exists '{status}':             {c:4d} ({pct:5.1f}%)")

        if "sidewalk_evidence" in gdf_roads.columns:
            print("  • Evidence Breakdown:")
            ev_counts = gdf_roads["sidewalk_evidence"].value_counts()
            for ev_name, ev_count in ev_counts.items():
                print(f"      - {ev_name}: {ev_count} segments")

    print("\n[5] SIDEWALK WIDTH DATA GAP (KEY FINDING):")
    if not gdf_footways.empty and "width_status" in gdf_footways.columns:
        measured = sum(gdf_footways["width_status"] == "measured")
        unknown = sum(gdf_footways["width_status"] == "unknown")
        pct_unknown = (unknown / len(gdf_footways)) * 100
        print(f"  • Footways with width measurement: {measured} ({100 - pct_unknown:.1f}%)")
        print(f"  • Footways with width UNKNOWN:     {unknown} ({pct_unknown:.1f}%)")
        print("  -> CONFIRMED: Width cannot be obtained from OSM alone in Bangkok.")
        print("  -> Phase 2 Next Step: Computer Vision (Mapillary) will fill this gap!")

    print("\n" + "=" * 70)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run OSM pedestrian extraction pipeline for Lumphini pilot area."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=PROJECT_ROOT / "configs/config.yaml",
        help="Path to project config YAML file.",
    )
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="Skip downloading from Overpass and use existing raw JSON files.",
    )
    args = parser.parse_args()

    raw_dir = PROJECT_ROOT / "data/raw/osm"
    processed_dir = PROJECT_ROOT / "data/processed/osm"
    figures_dir = PROJECT_ROOT / "reports/figures"

    # Step 1: Download
    if not args.skip_download:
        logger.info("=== STEP 1: DOWNLOADING OSM DATA FROM OVERPASS API ===")
        download_lumphini_osm(config_path=args.config)
    else:
        logger.info("=== STEP 1: SKIPPING DOWNLOAD (USING EXISTING RAW DATA) ===")

    # Step 2: Ingest & Process
    logger.info("=== STEP 2: INGESTING AND NORMALIZING GEOJSON LAYERS ===")
    process_lumphini_osm(raw_osm_dir=raw_dir, processed_osm_dir=processed_dir)

    # Step 3: Visualize
    logger.info("=== STEP 3: GENERATING ACCESSIBILITY MAPS ===")
    generate_all_maps(processed_osm_dir=processed_dir, figures_dir=figures_dir)

    # Step 4: Statistical Audit
    print_statistical_audit(processed_dir=processed_dir)
    logger.info("=== PIPELINE EXECUTION COMPLETED SUCCESSFULLY ===")


if __name__ == "__main__":
    main()
