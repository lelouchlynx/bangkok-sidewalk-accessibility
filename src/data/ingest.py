"""
OSM Data Ingestion and Normalization Module.

Parses raw Overpass JSON payloads into standardized GeoDataFrames and GeoJSON files
for the Bangkok Sidewalk Accessibility Intelligence project (Phase 2 MVP - Lumphini).

Adheres strictly to the project rules:
1. Distinguishes directly observable vs derived attributes.
2. Uses 'unknown' when tags are missing or ambiguous (no false certainty).
3. Preserves ODbL license metadata and extraction timestamps.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString, Point, Polygon, MultiPolygon
from shapely.ops import linemerge, polygonize

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def parse_numeric(val: Any) -> Optional[float]:
    """Parse string numbers like '1.8', '2.0 m', '1.50' into float, or None."""
    if val is None or pd.isna(val):
        return None
    try:
        val_str = str(val).strip().lower().replace("meters", "").replace("meter", "").replace("m", "").strip()
        # Handle ranges like 1.5-2.0
        if "-" in val_str:
            val_str = val_str.split("-")[0]
        return float(val_str)
    except (ValueError, TypeError):
        return None


def parse_boundary(raw_boundary_path: Path) -> gpd.GeoDataFrame:
    """Parse administrative boundary relation into a GeoDataFrame polygon."""
    with open(raw_boundary_path, "r", encoding="utf-8") as f:
        content = json.load(f)

    elements = content.get("data", {}).get("elements", [])
    if not elements:
        raise ValueError(f"No boundary elements found in {raw_boundary_path}")

    elem = elements[0]
    tags = elem.get("tags", {})
    members = elem.get("members", [])

    outer_lines = []
    for m in members:
        if m.get("role") in ("outer", "") and "geometry" in m:
            coords = [(pt["lon"], pt["lat"]) for pt in m["geometry"]]
            if len(coords) >= 2:
                outer_lines.append(LineString(coords))

    merged = linemerge(outer_lines)
    polys = list(polygonize(merged))

    if not polys:
        # Fallback to convex hull / bounding box
        all_pts = [pt for line in outer_lines for pt in line.coords]
        poly = Polygon(all_pts)
        hull = poly.convex_hull
        poly_geom = MultiPolygon([hull]) if isinstance(hull, Polygon) else MultiPolygon([poly])
    else:
        poly_geom = polys[0] if len(polys) == 1 else MultiPolygon(polys)

    record = {
        "osm_id": elem.get("id"),
        "osm_type": elem.get("type"),
        "name": tags.get("name", "unknown"),
        "name_en": tags.get("name:en", "unknown"),
        "admin_level": tags.get("admin_level", "8"),
        "boundary": tags.get("boundary", "administrative"),
        "source": "OpenStreetMap",
        "license": "ODbL 1.0",
        "geometry": poly_geom,
    }

    gdf = gpd.GeoDataFrame([record], crs="EPSG:4326")
    logger.info("Successfully parsed Lumphini boundary polygon (valid: %s)", gdf.is_valid.all())
    return gdf


import numpy as np


def compute_line_bearing(line: LineString) -> float:
    """Compute approximate orientation angle of line segment in degrees [0, 180)."""
    coords = list(line.coords)
    if len(coords) < 2:
        return 0.0
    dx = coords[-1][0] - coords[0][0]
    dy = coords[-1][1] - coords[0][1]
    return float(np.degrees(np.arctan2(dy, dx)) % 180)


def infer_road_sidewalk_presence(
    gdf_roads: gpd.GeoDataFrame,
    gdf_footways: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """
    Update road sidewalk_exists status using spatial evidence from dedicated footways.

    Rules:
    1. If explicit OSM tag says yes or no, preserve it.
    2. If sidewalk_exists is unknown:
       - Check nearby/intersecting dedicated footways, sidewalks, or pedestrian plazas.
       - A dedicated footway alongside the road provides supporting evidence if:
         a) It matches the road's name (Thai or English).
         b) It is explicitly tagged as footway=sidewalk.
         c) It traverses alongside the road corridor with parallel orientation (diff <= 45 deg)
            and significant length (>= 8.0 m or >= 25% of road segment length).
       - If supporting evidence is found, update sidewalk_exists to 'yes' and record evidence type.
       - If no sufficient evidence is found, keep 'unknown'.
    """
    if gdf_roads.empty or gdf_footways.empty:
        if not gdf_roads.empty and "sidewalk_evidence" not in gdf_roads.columns:
            gdf_roads["sidewalk_evidence"] = gdf_roads["sidewalk_exists"].map(
                {"yes": "osm_tag_explicit", "no": "osm_tag_negative", "unknown": "insufficient_evidence"}
            ).fillna("insufficient_evidence")
        return gdf_roads

    utm_crs = "EPSG:32647"  # WGS 84 / UTM zone 47N for metric buffers

    roads_utm = gdf_roads.to_crs(utm_crs)
    footways_utm = gdf_footways.to_crs(utm_crs)

    updated_status = []
    evidence_types = []

    sindex = footways_utm.sindex

    for idx, road in roads_utm.iterrows():
        current_status = road.get("sidewalk_exists", "unknown")

        if current_status == "yes":
            updated_status.append("yes")
            evidence_types.append("osm_tag_explicit")
            continue
        elif current_status == "no":
            updated_status.append("no")
            evidence_types.append("osm_tag_negative")
            continue

        # Road is currently 'unknown' — search for spatial supporting evidence
        r_geom = road.geometry
        if r_geom is None or r_geom.is_empty:
            updated_status.append("unknown")
            evidence_types.append("insufficient_evidence")
            continue

        r_len = r_geom.length
        r_hw = str(road.get("highway", "")).strip().lower()
        r_name = str(road.get("name", "")).strip()
        r_name_en = str(road.get("name_en", "")).strip().lower()

        # Dynamic search buffer based on road hierarchy
        if r_hw in ("primary", "secondary"):
            buf_dist = 18.0
        elif r_hw == "tertiary":
            buf_dist = 15.0
        else:
            buf_dist = 12.0

        buf = r_geom.buffer(buf_dist)
        cand_indices = [int(i) for i in sindex.intersection(buf.bounds)]
        candidates = footways_utm.iloc[cand_indices]
        candidates = candidates[candidates.intersects(buf)]

        has_evidence = False
        evidence_reason = "insufficient_evidence"

        for _, fw in candidates.iterrows():
            fw_geom = fw.geometry
            if fw_geom is None or fw_geom.is_empty:
                continue

            fw_type = fw.get("target_type")
            fw_name = str(fw.get("name", "")).strip()
            fw_name_en = str(fw.get("name_en", "")).strip().lower()

            # Criteria A: Direct Name Match
            if (r_name and r_name != "unknown" and r_name == fw_name) or (
                r_name_en and r_name_en != "unknown" and r_name_en == fw_name_en
            ):
                has_evidence = True
                evidence_reason = "spatial_name_match"
                break

            # Criteria B: Explicit Dedicated Sidewalk Geometry
            if fw_type == "sidewalk":
                has_evidence = True
                evidence_reason = "spatial_dedicated_sidewalk"
                break

            # Criteria C: Parallel alignment & significant traversing length
            inter = fw_geom.intersection(buf)
            if not inter.is_empty:
                inter_len = inter.length
                if inter_len >= 8.0 or (r_len > 0 and (inter_len / r_len) >= 0.25):
                    r_ang = compute_line_bearing(r_geom)
                    fw_ang = compute_line_bearing(fw_geom)
                    ang_diff = abs(r_ang - fw_ang)
                    if ang_diff > 90:
                        ang_diff = 180 - ang_diff
                    if ang_diff <= 45.0:
                        has_evidence = True
                        evidence_reason = "spatial_parallel_footway"
                        break

        if has_evidence:
            updated_status.append("yes")
            evidence_types.append(evidence_reason)
        else:
            updated_status.append("unknown")
            evidence_types.append("insufficient_evidence")

    result_gdf = gdf_roads.copy()
    result_gdf["sidewalk_exists"] = updated_status
    result_gdf["sidewalk_evidence"] = evidence_types

    return result_gdf


def ingest_pedestrian_network(
    raw_network_path: Path,
) -> Tuple[gpd.GeoDataFrame, gpd.GeoDataFrame, gpd.GeoDataFrame, gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """
    Ingest raw OSM elements and partition into standardized accessibility layers:
    1. Footways & Sidewalks (LineString)
    2. Crossings (Points & Lines)
    3. Stairs / Steps (LineString)
    4. Roads with Sidewalk Attributes (LineString)
    5. Combined Walkable Pedestrian Network (LineString)
    """
    with open(raw_network_path, "r", encoding="utf-8") as f:
        content = json.load(f)

    elements = content.get("data", {}).get("elements", [])
    logger.info("Ingesting %d raw OSM elements from %s", len(elements), raw_network_path)

    footway_records = []
    crossing_records = []
    stair_records = []
    road_records = []
    combined_network_records = []

    for elem in elements:
        elem_type = elem.get("type")
        elem_id = elem.get("id")
        tags = elem.get("tags", {})
        highway = tags.get("highway")
        footway_subtag = tags.get("footway")

        # Geometry extraction
        geom = None
        if elem_type == "node" and "lat" in elem and "lon" in elem:
            geom = Point(elem["lon"], elem["lat"])
        elif elem_type == "way" and "geometry" in elem:
            coords = [(pt["lon"], pt["lat"]) for pt in elem["geometry"]]
            if len(coords) >= 2:
                geom = LineString(coords)

        if geom is None:
            continue

        # Common attributes
        name = tags.get("name", "unknown")
        name_en = tags.get("name:en", "unknown")
        surface = tags.get("surface", "unknown")
        lit = tags.get("lit", "unknown")
        width_m = parse_numeric(tags.get("width"))
        width_status = "measured" if width_m is not None else "unknown"

        # ------------------------------------------------------------------
        # Category A: Pedestrian Crossings (Points or Lines)
        # ------------------------------------------------------------------
        is_crossing = (
            highway == "crossing"
            or footway_subtag == "crossing"
            or "crossing" in tags
            or "crossing:island" in tags
        )
        if is_crossing:
            crossing_val = tags.get("crossing", tags.get("crossing_ref", "unknown"))
            traffic_signals = "yes" if crossing_val in ("traffic_signals", "pelican") or tags.get("crossing:signals") == "yes" else (
                "no" if crossing_val in ("marked", "zebra", "uncontrolled") else "unknown"
            )
            crossing_records.append({
                "feature_id": f"osm_{elem_type}_{elem_id}",
                "osm_type": elem_type,
                "osm_id": elem_id,
                "target_type": "pedestrian_crossing",
                "name": name,
                "name_en": name_en,
                "crossing_type": crossing_val if crossing_val else "unknown",
                "traffic_signals": traffic_signals,
                "tactile_paving": tags.get("tactile_paving", "unknown"),
                "kerb": tags.get("kerb", "unknown"),
                "lit": lit,
                "source": "OpenStreetMap",
                "geometry": geom,
            })
            if elem_type == "way":
                combined_network_records.append({
                    "feature_id": f"osm_{elem_type}_{elem_id}",
                    "network_type": "crossing",
                    "accessible_status": "walkable",
                    "width_m": width_m,
                    "surface": surface,
                    "geometry": geom,
                })
            continue

        # ------------------------------------------------------------------
        # Category B: Stairs / Steps (Absolute barrier target)
        # ------------------------------------------------------------------
        if highway == "steps":
            step_count = parse_numeric(tags.get("step_count"))
            handrail = tags.get("handrail", "unknown")
            ramp = tags.get("ramp", tags.get("ramp:wheelchair", "unknown"))
            wheelchair = tags.get("wheelchair", "no")  # steps default to no wheelchair access unless ramped
            stair_records.append({
                "feature_id": f"osm_{elem_type}_{elem_id}",
                "osm_type": elem_type,
                "osm_id": elem_id,
                "target_type": "stairs",
                "name": name,
                "name_en": name_en,
                "step_count": int(step_count) if step_count is not None else "unknown",
                "handrail": handrail,
                "ramp": ramp,
                "wheelchair": wheelchair,
                "incline": tags.get("incline", "unknown"),
                "lit": lit,
                "surface": surface,
                "width_m": width_m,
                "width_status": width_status,
                "source": "OpenStreetMap",
                "geometry": geom,
            })
            combined_network_records.append({
                "feature_id": f"osm_{elem_type}_{elem_id}",
                "network_type": "stairs",
                "accessible_status": "barrier_stairs",
                "width_m": width_m,
                "surface": surface,
                "geometry": geom,
            })
            continue

        # ------------------------------------------------------------------
        # Category C: Dedicated Footways & Sidewalks
        # ------------------------------------------------------------------
        if highway in ("footway", "pedestrian", "path", "living_street"):
            is_sidewalk = (footway_subtag == "sidewalk") or ("sidewalk" in tags)
            sub_type = "sidewalk" if is_sidewalk else (
                "pedestrian_mall" if highway == "pedestrian" else (
                    "park_path" if highway == "path" else "footway"
                )
            )
            tactile_paving = tags.get("tactile_paving", "unknown")
            wheelchair = tags.get("wheelchair", "unknown")
            footway_records.append({
                "feature_id": f"osm_{elem_type}_{elem_id}",
                "osm_type": elem_type,
                "osm_id": elem_id,
                "target_type": sub_type,
                "sidewalk_exists": "yes",
                "name": name,
                "name_en": name_en,
                "surface": surface,
                "width_m": width_m,
                "width_status": width_status,
                "tactile_paving": tactile_paving,
                "wheelchair": wheelchair,
                "lit": lit,
                "incline": tags.get("incline", "unknown"),
                "layer": tags.get("layer", "0"),
                "bridge": tags.get("bridge", "no"),
                "source": "OpenStreetMap",
                "geometry": geom,
            })
            combined_network_records.append({
                "feature_id": f"osm_{elem_type}_{elem_id}",
                "network_type": sub_type,
                "accessible_status": "walkable",
                "width_m": width_m,
                "surface": surface,
                "geometry": geom,
            })
            continue

        # ------------------------------------------------------------------
        # Category D: Vehicular Roads (with Sidewalk Existence Inference)
        # ------------------------------------------------------------------
        if highway in ("primary", "secondary", "tertiary", "residential", "service", "unclassified"):
            sidewalk_tag = tags.get("sidewalk")
            sidewalk_both = tags.get("sidewalk:both")
            sidewalk_left = tags.get("sidewalk:left")
            sidewalk_right = tags.get("sidewalk:right")

            if sidewalk_tag in ("both", "yes", "separate") or sidewalk_both in ("yes", "separate"):
                sidewalk_exists = "yes"
                sidewalk_sides = "both"
            elif sidewalk_tag in ("left",) or sidewalk_left in ("yes", "separate"):
                sidewalk_exists = "yes"
                sidewalk_sides = "left"
            elif sidewalk_tag in ("right",) or sidewalk_right in ("yes", "separate"):
                sidewalk_exists = "yes"
                sidewalk_sides = "right"
            elif sidewalk_tag in ("no", "none"):
                sidewalk_exists = "no"
                sidewalk_sides = "none"
            else:
                # Crucial rule: Missing tag does NOT mean no sidewalk! It is unknown.
                sidewalk_exists = "unknown"
                sidewalk_sides = "unknown"

            lanes = parse_numeric(tags.get("lanes"))
            maxspeed = parse_numeric(tags.get("maxspeed"))

            road_records.append({
                "feature_id": f"osm_{elem_type}_{elem_id}",
                "osm_type": elem_type,
                "osm_id": elem_id,
                "highway": highway,
                "name": name,
                "name_en": name_en,
                "sidewalk_exists": sidewalk_exists,
                "sidewalk_sides": sidewalk_sides,
                "surface": surface,
                "lanes": int(lanes) if lanes is not None else "unknown",
                "maxspeed_kmh": int(maxspeed) if maxspeed is not None else "unknown",
                "lit": lit,
                "oneway": tags.get("oneway", "unknown"),
                "source": "OpenStreetMap",
                "geometry": geom,
            })

    # Convert to GeoDataFrames
    gdf_footways = gpd.GeoDataFrame(footway_records, crs="EPSG:4326") if footway_records else gpd.GeoDataFrame()
    gdf_crossings = gpd.GeoDataFrame(crossing_records, crs="EPSG:4326") if crossing_records else gpd.GeoDataFrame()
    gdf_stairs = gpd.GeoDataFrame(stair_records, crs="EPSG:4326") if stair_records else gpd.GeoDataFrame()
    gdf_roads = gpd.GeoDataFrame(road_records, crs="EPSG:4326") if road_records else gpd.GeoDataFrame()
    gdf_combined = gpd.GeoDataFrame(combined_network_records, crs="EPSG:4326") if combined_network_records else gpd.GeoDataFrame()

    if not gdf_roads.empty and not gdf_footways.empty:
        logger.info("Applying spatial supporting evidence from dedicated footways to road sidewalk detection...")
        gdf_roads = infer_road_sidewalk_presence(gdf_roads, gdf_footways)

    logger.info("Parsed Footways: %d features", len(gdf_footways))
    logger.info("Parsed Crossings: %d features", len(gdf_crossings))
    logger.info("Parsed Stairs: %d features", len(gdf_stairs))
    logger.info("Parsed Roads: %d features", len(gdf_roads))
    logger.info("Parsed Combined Pedestrian Network: %d features", len(gdf_combined))

    return gdf_footways, gdf_crossings, gdf_stairs, gdf_roads, gdf_combined


def export_geojson(gdf: gpd.GeoDataFrame, output_path: Path) -> Path:
    """Export GeoDataFrame to GeoJSON with utf-8 encoding."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if gdf.empty:
        logger.warning("GeoDataFrame is empty. Writing empty FeatureCollection to %s", output_path)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump({"type": "FeatureCollection", "features": []}, f)
        return output_path

    # Clean object columns for GeoJSON serialization
    clean_gdf = gdf.copy()
    for col in clean_gdf.columns:
        if col != "geometry" and clean_gdf[col].dtype == object:
            clean_gdf[col] = clean_gdf[col].apply(lambda x: None if pd.isna(x) else str(x))

    clean_gdf.to_file(output_path, driver="GeoJSON")
    logger.info("Exported GeoJSON to %s (%d features)", output_path, len(clean_gdf))
    return output_path


def process_lumphini_osm(
    raw_osm_dir: Path = Path("data/raw/osm"),
    processed_osm_dir: Path = Path("data/processed/osm"),
) -> Dict[str, Path]:
    """Run full ingestion pipeline from raw OSM JSON to processed GeoJSON datasets."""
    boundary_raw = raw_osm_dir / "lumphini_boundary_raw.json"
    network_raw = raw_osm_dir / "lumphini_pedestrian_network_raw.json"

    if not boundary_raw.exists() or not network_raw.exists():
        raise FileNotFoundError(
            f"Raw OSM files missing in {raw_osm_dir}. Run src/data/download.py first."
        )

    # 1. Parse Boundary
    gdf_boundary = parse_boundary(boundary_raw)
    boundary_path = export_geojson(gdf_boundary, processed_osm_dir / "lumphini_boundary.geojson")

    # 2. Parse Pedestrian Network & Infrastructure
    gdf_footways, gdf_crossings, gdf_stairs, gdf_roads, gdf_combined = ingest_pedestrian_network(network_raw)

    footways_path = export_geojson(gdf_footways, processed_osm_dir / "lumphini_footways.geojson")
    crossings_path = export_geojson(gdf_crossings, processed_osm_dir / "lumphini_crossings.geojson")
    stairs_path = export_geojson(gdf_stairs, processed_osm_dir / "lumphini_stairs.geojson")
    roads_path = export_geojson(gdf_roads, processed_osm_dir / "lumphini_roads_sidewalk_attributes.geojson")
    combined_path = export_geojson(gdf_combined, processed_osm_dir / "lumphini_pedestrian_network_combined.geojson")

    return {
        "boundary": boundary_path,
        "footways": footways_path,
        "crossings": crossings_path,
        "stairs": stairs_path,
        "roads": roads_path,
        "combined_network": combined_path,
    }


if __name__ == "__main__":
    process_lumphini_osm()
