"""
Data Validation Module for Bangkok Sidewalk Accessibility Intelligence.

Validates raw Overpass API JSON payloads and processed GeoJSON layers against
project schema requirements, CRS expectations, topological validity, and the
strict 'unknown' missing-value rule.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Sequence

import geopandas as gpd

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

EXPECTED_LAYER_SCHEMAS: Dict[str, List[str]] = {
    "boundary": [
        "osm_id",
        "osm_type",
        "name",
        "name_en",
        "admin_level",
        "boundary",
        "source",
        "license",
        "geometry",
    ],
    "footways": [
        "feature_id",
        "osm_type",
        "osm_id",
        "target_type",
        "sidewalk_exists",
        "name",
        "name_en",
        "surface",
        "width_m",
        "width_status",
        "tactile_paving",
        "wheelchair",
        "lit",
        "incline",
        "layer",
        "bridge",
        "source",
        "geometry",
    ],
    "crossings": [
        "feature_id",
        "osm_type",
        "osm_id",
        "target_type",
        "name",
        "name_en",
        "crossing_type",
        "traffic_signals",
        "tactile_paving",
        "kerb",
        "lit",
        "source",
        "geometry",
    ],
    "stairs": [
        "feature_id",
        "osm_type",
        "osm_id",
        "target_type",
        "name",
        "name_en",
        "step_count",
        "handrail",
        "ramp",
        "wheelchair",
        "incline",
        "lit",
        "surface",
        "width_m",
        "width_status",
        "source",
        "geometry",
    ],
    "roads": [
        "feature_id",
        "osm_type",
        "osm_id",
        "highway",
        "name",
        "name_en",
        "sidewalk_exists",
        "sidewalk_sides",
        "surface",
        "lanes",
        "maxspeed_kmh",
        "lit",
        "oneway",
        "source",
        "sidewalk_evidence",
        "geometry",
    ],
    "combined_network": [
        "feature_id",
        "network_type",
        "accessible_status",
        "width_m",
        "surface",
        "geometry",
    ],
}


def validate_raw_osm_payload(raw_json_path: Path) -> Dict[str, Any]:
    """
    Validate that a raw Overpass JSON file exists, contains required audit
    metadata (license, source, timestamp, query), and has non-empty elements.
    """
    if not raw_json_path.exists():
        raise FileNotFoundError(f"Raw OSM file does not exist: {raw_json_path}")

    with open(raw_json_path, "r", encoding="utf-8") as f:
        payload = json.load(f)

    if "metadata" not in payload or "data" not in payload:
        raise ValueError(f"Raw OSM file {raw_json_path} missing top-level 'metadata' or 'data' keys.")

    meta = payload["metadata"]
    required_meta_keys = (
        "project",
        "phase",
        "download_timestamp_utc",
        "source",
        "license",
        "element_count",
        "query",
    )
    missing_meta = [k for k in required_meta_keys if k not in meta]
    if missing_meta:
        raise ValueError(f"Raw OSM metadata in {raw_json_path} missing keys: {missing_meta}")

    elements = payload["data"].get("elements", [])
    if not elements:
        raise ValueError(f"Raw OSM payload {raw_json_path} contains 0 elements.")

    if meta["element_count"] != len(elements):
        raise ValueError(
            f"Metadata element_count ({meta['element_count']}) does not match "
            f"actual elements length ({len(elements)}) in {raw_json_path}."
        )

    return {
        "path": str(raw_json_path),
        "valid": True,
        "element_count": len(elements),
        "timestamp_utc": meta["download_timestamp_utc"],
    }


def validate_layer_gdf(
    gdf: gpd.GeoDataFrame,
    layer_name: str,
    required_columns: Sequence[str] | None = None,
) -> Dict[str, Any]:
    """
    Validate a processed GeoDataFrame layer for non-emptiness, required schema,
    CRS definition, and geometry validity.
    """
    if gdf.empty:
        raise ValueError(f"Layer '{layer_name}' is empty.")

    if gdf.crs is None:
        raise ValueError(f"Layer '{layer_name}' has no CRS defined.")

    expected_cols = list(required_columns or EXPECTED_LAYER_SCHEMAS.get(layer_name, []))
    missing_cols = [c for c in expected_cols if c not in gdf.columns]
    if missing_cols:
        raise ValueError(f"Layer '{layer_name}' is missing required columns: {missing_cols}")

    if gdf.geometry.isna().any() or gdf.geometry.is_empty.any():
        raise ValueError(f"Layer '{layer_name}' contains null or empty geometries.")

    if not gdf.geometry.is_valid.all():
        invalid_count = int((~gdf.geometry.is_valid).sum())
        raise ValueError(f"Layer '{layer_name}' contains {invalid_count} topologically invalid geometries.")

    return {
        "layer": layer_name,
        "valid": True,
        "feature_count": len(gdf),
        "crs": str(gdf.crs),
    }


def validate_all_layers(layers: Dict[str, gpd.GeoDataFrame]) -> Dict[str, Dict[str, Any]]:
    """Validate all 6 Lumphini processed layers and domain-specific invariants."""
    report: Dict[str, Dict[str, Any]] = {}
    for name, expected_cols in EXPECTED_LAYER_SCHEMAS.items():
        if name not in layers:
            raise KeyError(f"Expected layer '{name}' not found in loaded layers.")
        report[name] = validate_layer_gdf(layers[name], name, expected_cols)

    # Check domain invariants
    roads = layers["roads"]
    allowed_sidewalk_status = {"yes", "no", "unknown"}
    actual_status = set(roads["sidewalk_exists"].unique())
    if not actual_status.issubset(allowed_sidewalk_status):
        raise ValueError(f"Invalid sidewalk_exists values in roads: {actual_status - allowed_sidewalk_status}")

    footways = layers["footways"]
    allowed_width_status = {"measured", "unknown"}
    actual_width_status = set(footways["width_status"].unique())
    if not actual_width_status.issubset(allowed_width_status):
        raise ValueError(f"Invalid width_status values in footways: {actual_width_status - allowed_width_status}")

    return report
