"""
Geospatial Data Loader Module.

Provides helper utilities to load, project, and inspect processed GeoJSON datasets
for the Bangkok Sidewalk Accessibility Intelligence project.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, Optional

import geopandas as gpd

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

DEFAULT_PROCESSED_DIR = Path("data/processed/osm")
DEFAULT_BANGKOK_PROCESSED_DIR = Path("data/processed/osm/bangkok")
BANGKOK_UTM_CRS = "EPSG:32647"  # WGS 84 / UTM zone 47N (metric projection for Bangkok)


def load_lumphini_layers(
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    to_utm: bool = False,
) -> Dict[str, gpd.GeoDataFrame]:
    """
    Load all standardized GeoJSON layers for Lumphini.

    Parameters:
        processed_dir: Directory containing processed GeoJSON files.
        to_utm: If True, reprojects layers to UTM zone 47N (EPSG:32647) for metric calculations.

    Returns:
        Dictionary containing GeoDataFrames:
            - 'boundary': Lumphini administrative boundary polygon
            - 'footways': Dedicated sidewalks and paths
            - 'crossings': Pedestrian crossing points and ways
            - 'stairs': Stairs/step barrier segments
            - 'roads': Road network with sidewalk status
            - 'combined_network': Unified pedestrian routing network
    """
    layers = {
        "boundary": processed_dir / "lumphini_boundary.geojson",
        "footways": processed_dir / "lumphini_footways.geojson",
        "crossings": processed_dir / "lumphini_crossings.geojson",
        "stairs": processed_dir / "lumphini_stairs.geojson",
        "roads": processed_dir / "lumphini_roads_sidewalk_attributes.geojson",
        "combined_network": processed_dir / "lumphini_pedestrian_network_combined.geojson",
    }

    gdfs: Dict[str, gpd.GeoDataFrame] = {}
    for name, path in layers.items():
        if path.exists():
            gdf = gpd.read_file(path)
            if to_utm and not gdf.empty:
                gdf = gdf.to_crs(BANGKOK_UTM_CRS)
            gdfs[name] = gdf
            logger.info("Loaded layer '%s' with %d features (CRS: %s)", name, len(gdf), gdf.crs)
        else:
            logger.warning("Layer file not found: %s", path)
            gdfs[name] = gpd.GeoDataFrame()

    return gdfs


def load_bangkok_layers(
    processed_dir: Path = DEFAULT_BANGKOK_PROCESSED_DIR,
    to_utm: bool = False,
) -> Dict[str, gpd.GeoDataFrame]:
    """
    Load all standardized Bangkok-wide GeoJSON layers (50 districts + infrastructure).

    Returns:
        Dictionary containing GeoDataFrames:
            - 'districts': All 50 Bangkok administrative district polygons
            - 'footways': Dedicated sidewalks, paths, and cycleways
            - 'crossings': Pedestrian crossing points and ways
            - 'stairs': Stairs/step barrier segments
            - 'barriers': Curb, tactile paving, and physical barrier nodes
            - 'roads': Road network with sidewalk and cycleway status
            - 'combined_network': Unified pedestrian/wheeled routing network
    """
    layers = {
        "districts": processed_dir / "bangkok_districts.geojson",
        "footways": processed_dir / "bangkok_footways.geojson",
        "crossings": processed_dir / "bangkok_crossings.geojson",
        "stairs": processed_dir / "bangkok_stairs.geojson",
        "barriers": processed_dir / "bangkok_barriers.geojson",
        "roads": processed_dir / "bangkok_roads_sidewalk_attributes.geojson",
        "combined_network": processed_dir / "bangkok_pedestrian_network_combined.geojson",
    }

    gdfs: Dict[str, gpd.GeoDataFrame] = {}
    for name, path in layers.items():
        if path.exists():
            gdf = gpd.read_file(path)
            if to_utm and not gdf.empty:
                gdf = gdf.to_crs(BANGKOK_UTM_CRS)
            gdfs[name] = gdf
            logger.info("Loaded Bangkok layer '%s' with %d features (CRS: %s)", name, len(gdf), gdf.crs)
        else:
            logger.warning("Bangkok layer file not found: %s", path)
            gdfs[name] = gpd.GeoDataFrame()

    return gdfs


if __name__ == "__main__":
    layers = load_lumphini_layers(to_utm=True)
    for k, v in layers.items():
        print(f"Layer '{k}': {len(v)} features, total length / area: {v.length.sum():.2f}m")
