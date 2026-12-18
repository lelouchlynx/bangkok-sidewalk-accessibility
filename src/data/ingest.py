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
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import LineString, Point, Polygon, MultiPolygon
from shapely.ops import linemerge, polygonize

from src.accessibility.rules import (
    MAX_UNSPLIT_CURB_PROPAGATION_M,
    MIN_UNOBSTRUCTED_WIDTH_M,
    RAMP_DENSITY_STEP_M,
    SMOOTH_SURFACES,
    apply_rules_to_footways,
    evaluate_segment_accessibility_rule,
    sync_combined_network_with_footways,
)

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


def parse_bangkok_districts(raw_districts_path: Path) -> gpd.GeoDataFrame:
    """Parse all 50 Bangkok administrative district relations (admin_level=6) into a GeoDataFrame."""
    with open(raw_districts_path, "r", encoding="utf-8") as f:
        content = json.load(f)

    elements = content.get("data", {}).get("elements", [])
    if not elements:
        raise ValueError(f"No district elements found in {raw_districts_path}")

    records = []
    for elem in elements:
        if elem.get("type") != "relation":
            continue
        tags = elem.get("tags", {})
        members = elem.get("members", [])

        outer_lines = []
        for m in members:
            if m.get("role") in ("outer", "") and "geometry" in m:
                coords = [(pt["lon"], pt["lat"]) for pt in m["geometry"]]
                if len(coords) >= 2:
                    outer_lines.append(LineString(coords))

        poly_geom = None
        if outer_lines:
            merged = linemerge(outer_lines)
            polys = list(polygonize(merged))
            if polys:
                poly_geom = polys[0] if len(polys) == 1 else MultiPolygon(polys)
            else:
                all_pts = [pt for line in outer_lines for pt in line.coords]
                if len(all_pts) >= 3:
                    poly_geom = Polygon(all_pts).convex_hull

        if poly_geom is None and "bounds" in elem:
            b = elem["bounds"]
            poly_geom = Polygon([
                (b["minlon"], b["minlat"]),
                (b["maxlon"], b["minlat"]),
                (b["maxlon"], b["maxlat"]),
                (b["minlon"], b["maxlat"]),
            ])

        if poly_geom is None or poly_geom.is_empty:
            continue

        if not poly_geom.is_valid:
            poly_geom = poly_geom.buffer(0)

        name_th = tags.get("name:th", tags.get("name", "unknown"))
        name_en = tags.get("name:en", tags.get("int_name", name_th))
        # Clean 'District' / 'Khet' prefix/suffix for standardized district_name_en
        clean_en = (
            str(name_en)
            .replace("District", "")
            .replace("Khet ", "")
            .strip()
        )

        records.append({
            "osm_id": elem.get("id"),
            "osm_type": "relation",
            "district_code": tags.get("ISO3166-2", tags.get("ref", f"BKK-{elem.get('id')}")),
            "name": name_th,
            "name_en": name_en,
            "district_name_en": clean_en if clean_en else name_en,
            "admin_level": tags.get("admin_level", "6"),
            "boundary": tags.get("boundary", "administrative"),
            "source": "OpenStreetMap",
            "license": "ODbL 1.0",
            "geometry": poly_geom,
        })

    gdf = gpd.GeoDataFrame(records, crs="EPSG:4326")
    if not gdf.empty:
        gdf_utm = gdf.to_crs("EPSG:32647")
        gdf["area_km2"] = (gdf_utm.area / 1e6).round(3)
        gdf = gdf.sort_values("district_name_en").reset_index(drop=True)

    logger.info("Parsed %d Bangkok district boundaries (valid: %s)", len(gdf), gdf.is_valid.all() if not gdf.empty else False)
    return gdf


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
    gdf_crossings: Optional[gpd.GeoDataFrame] = None,
    relax_junction_alignment: bool = True,
) -> gpd.GeoDataFrame:
    """
    Update road sidewalk_exists status using spatial evidence from dedicated footways,
    shared flush pedestrian streets (pedestrian_mall, living_street), and crossings.

    Rules:
    1. If road itself is a shared flush pedestrian street (living_street or pedestrian),
       classify as sidewalk_exists='yes' with evidence 'shared_flush_street'.
    2. If explicit OSM tag says yes or no, preserve it.
    3. If sidewalk_exists is unknown:
       - Check nearby/intersecting dedicated footways, sidewalks, or pedestrian plazas.
       - A dedicated footway alongside the road provides supporting evidence if:
         a) It matches the road's name (Thai or English).
         b) It is explicitly tagged as footway=sidewalk or pedestrian_mall or living_street.
         c) It traverses alongside the road corridor with parallel orientation (diff <= 45 deg)
            or at junction/corners (diff <= 75 deg within intersection zone)
            with significant length (>= 5.0 m or >= 15% of road segment length).
         d) Snapped accessible crossing nodes connect across the corridor.
       - If supporting evidence is found, update sidewalk_exists to 'yes' and record evidence type.
       - If no sufficient evidence is found, keep 'unknown'.
    """
    if gdf_roads.empty:
        return gdf_roads

    utm_crs = "EPSG:32647"  # WGS 84 / UTM zone 47N for metric buffers

    roads_utm = gdf_roads.to_crs(utm_crs)
    has_footways = gdf_footways is not None and not gdf_footways.empty
    footways_utm = gdf_footways.to_crs(utm_crs) if has_footways else None
    crossings_utm = gdf_crossings.to_crs(utm_crs) if (gdf_crossings is not None and not gdf_crossings.empty) else None

    updated_status = []
    evidence_types = []

    sindex = footways_utm.sindex if has_footways else None
    cr_sindex = crossings_utm.sindex if crossings_utm is not None else None

    for idx, road in roads_utm.iterrows():
        current_status = road.get("sidewalk_exists", "unknown")
        r_hw = str(road.get("highway", "")).strip().lower()

        # Rule 1: Shared flush streets (living_street, pedestrian) are inherently walkable flush surfaces
        if r_hw in ("pedestrian", "living_street"):
            updated_status.append("yes")
            evidence_types.append("shared_flush_street")
            continue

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
        r_name = str(road.get("name", "")).strip()
        r_name_en = str(road.get("name_en", "")).strip().lower()

        # Dynamic search buffer based on road hierarchy (relaxed for wide avenues and junctions)
        if r_hw in ("primary", "secondary"):
            buf_dist = 24.0 if relax_junction_alignment else 18.0
        elif r_hw == "tertiary":
            buf_dist = 18.0 if relax_junction_alignment else 15.0
        else:
            buf_dist = 15.0 if relax_junction_alignment else 12.0

        buf = r_geom.buffer(buf_dist)
        has_evidence = False
        evidence_reason = "insufficient_evidence"

        if sindex is not None and footways_utm is not None:
            cand_indices = [int(i) for i in sindex.intersection(buf.bounds)]
            candidates = footways_utm.iloc[cand_indices]
            candidates = candidates[candidates.intersects(buf)]
        else:
            candidates = footways_utm.iloc[0:0] if footways_utm is not None else None

        # Check road endpoints for junction/corner analysis
        road_coords = list(r_geom.coords)
        road_endpoints = [Point(road_coords[0]), Point(road_coords[-1])] if len(road_coords) >= 2 else []

        candidates_iter = candidates.iterrows() if (candidates is not None and not candidates.empty) else []

        for _, fw in candidates_iter:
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

            # Criteria B: Explicit Dedicated Sidewalk or Shared Flush Street Geometry
            if fw_type == "sidewalk":
                has_evidence = True
                evidence_reason = "spatial_dedicated_sidewalk"
                break

            if relax_junction_alignment and fw_type in ("pedestrian_mall", "living_street"):
                has_evidence = True
                evidence_reason = "spatial_dedicated_sidewalk"
                break

            # Criteria C: Parallel alignment & significant traversing length
            inter = fw_geom.intersection(buf)
            if not inter.is_empty:
                inter_len = inter.length
                min_len = 5.0 if relax_junction_alignment else 8.0
                min_ratio = 0.15 if relax_junction_alignment else 0.25

                if inter_len >= min_len or (r_len > 0 and (inter_len / r_len) >= min_ratio):
                    r_ang = compute_line_bearing(r_geom)
                    fw_ang = compute_line_bearing(fw_geom)
                    ang_diff = abs(r_ang - fw_ang)
                    if ang_diff > 90:
                        ang_diff = 180 - ang_diff
                    if ang_diff <= 45.0:
                        has_evidence = True
                        evidence_reason = "spatial_parallel_footway"
                        break
                    # Corner and junction relaxation: footway turning or intersecting at road junction
                    if relax_junction_alignment and road_endpoints:
                        near_endpoint = any(pt.distance(fw_geom) <= 12.0 for pt in road_endpoints) or r_geom.intersects(fw_geom)
                        if near_endpoint and ang_diff <= 75.0 and (inter_len >= 4.0 or (r_len > 0 and (inter_len / r_len) >= 0.10)):
                            has_evidence = True
                            evidence_reason = "spatial_parallel_footway"
                            break

        # Criteria D: Crossing node presence across the corridor
        if not has_evidence and relax_junction_alignment and cr_sindex is not None and crossings_utm is not None:
            cr_cand_indices = [int(i) for i in cr_sindex.intersection(buf.bounds)]
            if cr_cand_indices:
                cr_cands = crossings_utm.iloc[cr_cand_indices]
                if (cr_cands.intersects(buf)).any():
                    has_evidence = True
                    evidence_reason = "spatial_parallel_footway"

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


def classify_accessibility_evidence(
    wheelchair_tag: str,
    bicycle_tag: str,
    cycleway_tag: str,
    is_stairs: bool = False,
    ramp_wheelchair: str = "unknown",
    ramp_bicycle: str = "unknown",
    kerb_tag: str = "unknown",
    surface_tag: str = "unknown",
    has_curb_ramp: bool = False,
    is_flush_street: bool = False,
    has_accessible_crossing: bool = False,
    width_m: Optional[float] = None,
    ramp_tag: str = "unknown",
) -> str:
    """
    Delegate segment accessibility classification to the unified rules engine
    (`src/accessibility/rules.py`), keeping bicycle evidence isolated from verified
    wheelchair compliance, enforcing the 1.50m width threshold, and requiring
    genuine curb-ramp or flush evidence (not bare crossing markings).
    """
    del has_accessible_crossing  # Crossing markings alone must not infer wheelchair accessibility
    target_type = "stairs" if is_stairs else ("pedestrian_mall" if is_flush_street else "footway")
    res = evaluate_segment_accessibility_rule({
        "target_type": target_type,
        "wheelchair": wheelchair_tag,
        "bicycle": bicycle_tag,
        "cycleway": cycleway_tag,
        "ramp": ramp_tag,
        "ramp_wheelchair": ramp_wheelchair,
        "ramp_bicycle": ramp_bicycle,
        "kerb": kerb_tag,
        "surface": surface_tag,
        "has_curb_ramp": has_curb_ramp,
        "width_m": width_m,
    })
    return str(res["evidence_class"])


def propagate_node_accessibility_to_ways(
    gdf_ways: gpd.GeoDataFrame,
    gdf_crossings: gpd.GeoDataFrame,
    gdf_barriers: Optional[gpd.GeoDataFrame] = None,
    snap_dist_m: float = 8.0,
) -> gpd.GeoDataFrame:
    """
    Spatially snap (EPSG:32647) point node attributes (kerb=lowered|flush|no,
    ramp=yes, wheelchair=yes) onto parent footway, road, or network LineStrings.

    Guardrails:
    - Bare crossing markings (zebra/marked/traffic_signals without a lowered/flush
      kerb or ramp) set `has_accessible_crossing=True` ONLY and NEVER upgrade a
      way to `verified_wheelchair`.
    - Locality guard: an unsplit way > 300m is only upgraded via point snapping if
      supported by dense curb ramps (>= 1 per 250m) to prevent one corner curb
      node from certifying multi-kilometer polylines.
    - Respects width_m < 1.50m regulatory barriers.
    """
    if gdf_ways.empty or (gdf_crossings.empty and (gdf_barriers is None or gdf_barriers.empty)):
        return gdf_ways

    utm_crs = "EPSG:32647"
    ways_utm = gdf_ways.to_crs(utm_crs)
    way_lengths_m = ways_utm.geometry.length.values

    candidate_pts = []

    # 1. Crossing Nodes (strictly separate curb ramps from crossing markings)
    if not gdf_crossings.empty:
        cr_pts = gdf_crossings[gdf_crossings.geometry.type == "Point"].copy()
        if not cr_pts.empty:
            cr_pts_utm = cr_pts.to_crs(utm_crs)
            for _, r in cr_pts_utm.iterrows():
                k = str(r.get("kerb", "unknown")).lower()
                tact = str(r.get("tactile_paving", "unknown")).lower()
                wc = str(r.get("wheelchair", "unknown")).lower()
                sig = str(r.get("traffic_signals", "unknown")).lower()
                cr_type = str(r.get("crossing_type", "unknown")).lower()

                has_ramp_node = k in ("lowered", "flush", "no") or wc in ("yes", "designated")
                is_accessible_crossing = (
                    has_ramp_node
                    or tact == "yes"
                    or sig == "yes"
                    or cr_type in ("traffic_signals", "pelican", "marked", "zebra")
                )
                if is_accessible_crossing:
                    candidate_pts.append({
                        "geometry": r.geometry,
                        "kerb": k if k in ("lowered", "flush", "no") else None,
                        "wheelchair": wc if wc in ("yes", "designated") else None,
                        "has_curb_ramp": has_ramp_node,
                        "has_accessible_crossing": is_accessible_crossing,
                    })

    # 2. Accessible Curb / Ramp Barrier Nodes
    if gdf_barriers is not None and not gdf_barriers.empty:
        br_pts = gdf_barriers[gdf_barriers.geometry.type == "Point"].copy()
        if not br_pts.empty:
            br_pts_utm = br_pts.to_crs(utm_crs)
            for _, r in br_pts_utm.iterrows():
                k = str(r.get("kerb", "unknown")).lower()
                wc = str(r.get("wheelchair", "unknown")).lower()
                role = str(r.get("node_role", "unknown")).lower()
                ramp = str(r.get("ramp", "unknown")).lower()

                has_ramp_node = k in ("lowered", "flush", "no") or ramp == "yes" or role == "accessible_curb_or_gate" or wc in ("yes", "designated")
                if has_ramp_node:
                    candidate_pts.append({
                        "geometry": r.geometry,
                        "kerb": k if k in ("lowered", "flush", "no") else None,
                        "wheelchair": wc if wc in ("yes", "designated") else None,
                        "has_curb_ramp": True,
                        "has_accessible_crossing": False,
                    })

    if not candidate_pts:
        return gdf_ways

    gdf_candidates = gpd.GeoDataFrame(candidate_pts, crs=utm_crs)
    sindex_ways = ways_utm.sindex

    pt_indices, way_indices = sindex_ways.query(
        gdf_candidates.geometry.values, predicate="dwithin", distance=snap_dist_m
    )

    way_has_curb_ramp = set()
    way_curb_ramp_counts: Counter[int] = Counter()
    way_has_acc_crossing = set()
    way_propagated_kerb: Dict[int, str] = {}
    way_propagated_wc = set()

    for w_i, p_i in zip(way_indices, pt_indices):
        cand = gdf_candidates.iloc[p_i]
        if cand["has_curb_ramp"]:
            way_has_curb_ramp.add(w_i)
            way_curb_ramp_counts[w_i] += 1
        if cand["has_accessible_crossing"]:
            way_has_acc_crossing.add(w_i)
        if cand["kerb"] and w_i not in way_propagated_kerb:
            way_propagated_kerb[w_i] = cand["kerb"]
        if cand["wheelchair"] == "yes":
            way_propagated_wc.add(w_i)

    out = gdf_ways.copy()
    if "has_curb_ramp" not in out.columns:
        out["has_curb_ramp"] = False
    if "has_accessible_crossing" not in out.columns:
        out["has_accessible_crossing"] = False
    if "curb_ramp_node_count" not in out.columns:
        out["curb_ramp_node_count"] = 0

    for w_i in way_has_curb_ramp:
        out.iloc[w_i, out.columns.get_loc("has_curb_ramp")] = True
        out.iloc[w_i, out.columns.get_loc("curb_ramp_node_count")] = int(way_curb_ramp_counts[w_i])
    for w_i in way_has_acc_crossing:
        out.iloc[w_i, out.columns.get_loc("has_accessible_crossing")] = True
    for w_i, k_val in way_propagated_kerb.items():
        seg_len_m = float(way_lengths_m[w_i])
        ramp_cnt = int(way_curb_ramp_counts[w_i])
        required_nodes = max(2, int(seg_len_m // RAMP_DENSITY_STEP_M))
        is_local = (seg_len_m <= MAX_UNSPLIT_CURB_PROPAGATION_M) or (ramp_cnt >= required_nodes)
        if is_local and "kerb" in out.columns and str(out.iloc[w_i]["kerb"]).lower() in ("unknown", "", "none", "nan"):
            out.iloc[w_i, out.columns.get_loc("kerb")] = k_val

    # Upgrade walkable_unverified segments ONLY with genuine curb ramp + smoothness + locality + width >= 1.50m
    if "accessibility_evidence_class" in out.columns:
        if "wheelchair_evidence_source" not in out.columns:
            out["wheelchair_evidence_source"] = "osm_explicit"

        for idx in range(len(out)):
            curr_class = out.iloc[idx]["accessibility_evidence_class"]
            if curr_class != "walkable_unverified":
                continue

            target_type = str(out.iloc[idx].get("target_type", out.iloc[idx].get("network_type", "")))
            surface = str(out.iloc[idx].get("surface", "unknown")).lower()
            smooth = surface in SMOOTH_SURFACES
            wc = str(out.iloc[idx].get("wheelchair", "unknown")).lower()
            bike = str(out.iloc[idx].get("bicycle", "unknown")).lower()
            cway = str(out.iloc[idx].get("cycleway", "unknown")).lower()

            raw_w = out.iloc[idx].get("width_m")
            try:
                w_val = float(raw_w) if raw_w is not None and not pd.isna(raw_w) else None
            except (ValueError, TypeError):
                w_val = None
            if w_val is not None and w_val < MIN_UNOBSTRUCTED_WIDTH_M:
                continue

            is_bike = bike in ("yes", "designated") or cway not in ("unknown", "no", "none", "nan", "") or target_type == "cycleway"
            if is_bike:
                continue

            seg_len_m = float(way_lengths_m[idx])
            ramp_cnt = int(out.iloc[idx]["curb_ramp_node_count"])
            required_nodes = max(2, int(seg_len_m // RAMP_DENSITY_STEP_M))
            is_local = (seg_len_m <= MAX_UNSPLIT_CURB_PROPAGATION_M) or (ramp_cnt >= required_nodes)

            has_explicit_flush = (
                target_type in ("pedestrian_mall", "living_street")
                or str(out.iloc[idx].get("ramp", "unknown")).lower() == "yes"
            )
            has_genuine_ramp = bool(out.iloc[idx]["has_curb_ramp"]) and is_local

            if smooth and (has_explicit_flush or has_genuine_ramp) and target_type != "stairs" and wc != "no":
                out.iloc[idx, out.columns.get_loc("accessibility_evidence_class")] = "verified_wheelchair"
                out.iloc[idx, out.columns.get_loc("wheelchair_evidence_source")] = "node_curb_propagation"
                if idx in way_propagated_wc and "wheelchair" in out.columns and wc in ("unknown", "", "none", "nan"):
                    out.iloc[idx, out.columns.get_loc("wheelchair")] = "yes"

    return out


def extract_barriers_and_curbs(elements: List[Dict[str, Any]]) -> gpd.GeoDataFrame:
    """Extract physical barrier nodes, curb transition nodes, and tactile paving points."""
    records = []
    for elem in elements:
        if elem.get("type") != "node" or "lat" not in elem or "lon" not in elem:
            continue
        tags = elem.get("tags", {})
        if not tags:
            continue
        # Skip crossings already captured in crossing layer unless they also have barrier/kerb tags
        has_barrier = "barrier" in tags
        has_kerb = "kerb" in tags
        has_tactile = "tactile_paving" in tags
        if not (has_barrier or has_kerb or has_tactile):
            continue

        barrier_type = tags.get("barrier", "none")
        kerb_type = tags.get("kerb", "unknown")
        tactile = tags.get("tactile_paving", "unknown")
        wheelchair = tags.get("wheelchair", "unknown")
        bicycle = tags.get("bicycle", "unknown")

        if kerb_type in ("flush", "lowered") or wheelchair in ("yes", "designated"):
            node_role = "accessible_curb_or_gate"
        elif barrier_type in ("block", "bollard", "chain", "turnstile", "stile", "Jersey_barrier", "lift_gate", "swing_gate") or kerb_type == "raised":
            node_role = "physical_obstacle"
        elif barrier_type in ("gate", "entrance", "kerb"):
            node_role = "controlled_transition"
        else:
            node_role = "transition_node"

        records.append({
            "feature_id": f"osm_node_{elem['id']}",
            "osm_type": "node",
            "osm_id": elem["id"],
            "node_role": node_role,
            "barrier_type": barrier_type,
            "kerb": kerb_type,
            "tactile_paving": tactile,
            "wheelchair": wheelchair,
            "bicycle": bicycle,
            "source": "OpenStreetMap",
            "geometry": Point(elem["lon"], elem["lat"]),
        })

    return gpd.GeoDataFrame(records, crs="EPSG:4326") if records else gpd.GeoDataFrame()


def ingest_pedestrian_network_elements(
    elements: List[Dict[str, Any]],
    propagate_nodes: bool = True,
) -> Tuple[gpd.GeoDataFrame, gpd.GeoDataFrame, gpd.GeoDataFrame, gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """Ingest a list of raw OSM element dicts into the 5 standardized layers."""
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
        bicycle_tag = tags.get("bicycle", "designated" if highway == "cycleway" else "unknown")
        cycleway_tag = (
            tags.get("cycleway")
            or tags.get("cycleway:both")
            or tags.get("cycleway:left")
            or tags.get("cycleway:right")
            or ("dedicated_cycleway" if highway == "cycleway" else "unknown")
        )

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
            kerb_val = tags.get("kerb", "unknown")
            wheelchair_val = tags.get("wheelchair", "unknown")
            ramp_tag = tags.get("ramp", "unknown")
            ev_class = classify_accessibility_evidence(
                wheelchair_tag="yes" if (kerb_val in ("flush", "lowered", "no") and wheelchair_val != "no") else wheelchair_val,
                bicycle_tag=bicycle_tag,
                cycleway_tag=cycleway_tag,
                kerb_tag=kerb_val,
                surface_tag=surface,
                width_m=width_m,
                ramp_tag=ramp_tag,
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
                "kerb": kerb_val,
                "wheelchair": wheelchair_val,
                "bicycle": bicycle_tag,
                "accessibility_evidence_class": ev_class,
                "lit": lit,
                "source": "OpenStreetMap",
                "geometry": geom,
            })
            if elem_type == "way":
                combined_network_records.append({
                    "feature_id": f"osm_{elem_type}_{elem_id}",
                    "network_type": "crossing",
                    "accessible_status": "walkable",
                    "accessibility_evidence_class": ev_class,
                    "bicycle": bicycle_tag,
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
            ramp_wheelchair = tags.get("ramp:wheelchair", "unknown")
            ramp_bicycle = tags.get("ramp:bicycle", "unknown")
            wheelchair = tags.get("wheelchair", "no")  # steps default to no wheelchair access unless ramped
            ev_class = classify_accessibility_evidence(
                wheelchair_tag=wheelchair,
                bicycle_tag=bicycle_tag,
                cycleway_tag=cycleway_tag,
                is_stairs=True,
                ramp_wheelchair=ramp_wheelchair,
                ramp_bicycle=ramp_bicycle,
                width_m=width_m,
                ramp_tag=ramp,
            )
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
                "ramp_wheelchair": ramp_wheelchair,
                "ramp_bicycle": ramp_bicycle,
                "wheelchair": wheelchair,
                "bicycle": bicycle_tag,
                "accessibility_evidence_class": ev_class,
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
                "accessibility_evidence_class": ev_class,
                "bicycle": bicycle_tag,
                "width_m": width_m,
                "surface": surface,
                "geometry": geom,
            })
            continue

        # ------------------------------------------------------------------
        # Category C: Dedicated Footways, Sidewalks & Shared Cycleways
        # ------------------------------------------------------------------
        if highway in ("footway", "pedestrian", "path", "living_street", "cycleway"):
            is_sidewalk = (footway_subtag == "sidewalk") or ("sidewalk" in tags)
            sub_type = "sidewalk" if is_sidewalk else (
                "cycleway" if highway == "cycleway" else (
                    "pedestrian_mall" if highway == "pedestrian" else (
                        "park_path" if highway == "path" else "footway"
                    )
                )
            )
            tactile_paving = tags.get("tactile_paving", "unknown")
            wheelchair = tags.get("wheelchair", "unknown")
            kerb_val = tags.get("kerb", "unknown")
            ramp_tag = tags.get("ramp", "unknown")
            ramp_wc = tags.get("ramp:wheelchair", "unknown")
            ramp_bike = tags.get("ramp:bicycle", "unknown")
            is_flush = sub_type in ("pedestrian_mall", "living_street")
            ev_class = classify_accessibility_evidence(
                wheelchair_tag=wheelchair,
                bicycle_tag=bicycle_tag,
                cycleway_tag=cycleway_tag,
                ramp_wheelchair=ramp_wc,
                ramp_bicycle=ramp_bike,
                kerb_tag=kerb_val,
                surface_tag=surface,
                is_flush_street=is_flush,
                width_m=width_m,
                ramp_tag=ramp_tag,
            )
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
                "kerb": kerb_val,
                "ramp": ramp_tag,
                "ramp_wheelchair": ramp_wc,
                "ramp_bicycle": ramp_bike,
                "wheelchair": wheelchair,
                "bicycle": bicycle_tag,
                "cycleway": cycleway_tag,
                "accessibility_evidence_class": ev_class,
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
                "accessible_status": "barrier_narrow" if ev_class == "inaccessible" else "walkable",
                "accessibility_evidence_class": ev_class,
                "bicycle": bicycle_tag,
                "width_m": width_m,
                "surface": surface,
                "geometry": geom,
            })
            continue

        # ------------------------------------------------------------------
        # Category D: Vehicular Roads & Shared Streets (with Sidewalk Attributes)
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
                "cycleway": cycleway_tag,
                "bicycle": bicycle_tag,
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
        gdf_roads = infer_road_sidewalk_presence(gdf_roads, gdf_footways, gdf_crossings=gdf_crossings)

    # Node-to-edge attribute propagation for crossings (when run as single-pass)
    if propagate_nodes and not gdf_crossings.empty:
        logger.info("Propagating accessible curb cuts and crossings to footways, roads, and combined network...")
        gdf_footways = propagate_node_accessibility_to_ways(gdf_footways, gdf_crossings)
        gdf_roads = propagate_node_accessibility_to_ways(gdf_roads, gdf_crossings)
        gdf_combined = propagate_node_accessibility_to_ways(gdf_combined, gdf_crossings)

    if propagate_nodes and not gdf_footways.empty:
        gdf_footways = apply_rules_to_footways(gdf_footways)
        gdf_combined = sync_combined_network_with_footways(gdf_combined, gdf_footways)

    logger.info("Parsed Footways: %d features", len(gdf_footways))
    logger.info("Parsed Crossings: %d features", len(gdf_crossings))
    logger.info("Parsed Stairs: %d features", len(gdf_stairs))
    logger.info("Parsed Roads: %d features", len(gdf_roads))
    logger.info("Parsed Combined Pedestrian Network: %d features", len(gdf_combined))

    return gdf_footways, gdf_crossings, gdf_stairs, gdf_roads, gdf_combined


def ingest_pedestrian_network(
    raw_network_path: Path,
) -> Tuple[gpd.GeoDataFrame, gpd.GeoDataFrame, gpd.GeoDataFrame, gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """
    Ingest raw OSM elements from a JSON file and partition into standardized accessibility layers:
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
    return ingest_pedestrian_network_elements(elements)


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


def process_bangkok_osm(
    raw_bangkok_dir: Path = Path("data/raw/osm/bangkok"),
    processed_bangkok_dir: Path = Path("data/processed/osm/bangkok"),
) -> Dict[str, Path]:
    """
    Run full ingestion pipeline for all 50 Bangkok districts and citywide
    pedestrian, cycleway, crossing, stair, barrier, and road layers.
    """
    processed_bangkok_dir.mkdir(parents=True, exist_ok=True)
    districts_raw = raw_bangkok_dir / "bangkok_districts_raw.json"
    if not districts_raw.exists():
        raise FileNotFoundError(
            f"Raw Bangkok district file missing at {districts_raw}. Run download_bangkok_osm() first."
        )

    # 1. Parse all 50 Bangkok administrative districts
    gdf_districts = parse_bangkok_districts(districts_raw)
    districts_path = export_geojson(gdf_districts, processed_bangkok_dir / "bangkok_districts.geojson")

    # 2. Merge deduplicated elements across citywide partitions
    partition_files = [
        raw_bangkok_dir / "bangkok_pedestrian_ways_raw.json",
        raw_bangkok_dir / "bangkok_crossings_barriers_raw.json",
        raw_bangkok_dir / "bangkok_roads_sidewalk_raw.json",
    ]
    seen_ids = set()
    merged_elements: List[Dict[str, Any]] = []
    for pfile in partition_files:
        if not pfile.exists():
            logger.warning("Partition file %s not found, skipping.", pfile)
            continue
        with open(pfile, "r", encoding="utf-8") as f:
            payload = json.load(f)
        for el in payload.get("data", {}).get("elements", []):
            key = (el.get("type"), el.get("id"))
            if key not in seen_ids:
                seen_ids.add(key)
                merged_elements.append(el)

    logger.info("Merged %d unique Bangkok-wide OSM elements across partitions", len(merged_elements))

    gdf_footways, gdf_crossings, gdf_stairs, gdf_roads, gdf_combined = ingest_pedestrian_network_elements(
        merged_elements, propagate_nodes=False
    )
    gdf_barriers = extract_barriers_and_curbs(merged_elements)

    if not gdf_crossings.empty or not gdf_barriers.empty:
        logger.info("Propagating crossings and barrier curb cuts to Bangkok layers in a single pass...")
        gdf_footways = propagate_node_accessibility_to_ways(gdf_footways, gdf_crossings, gdf_barriers)
        gdf_roads = propagate_node_accessibility_to_ways(gdf_roads, gdf_crossings, gdf_barriers)
        gdf_combined = propagate_node_accessibility_to_ways(gdf_combined, gdf_crossings, gdf_barriers)

    if not gdf_footways.empty:
        gdf_footways = apply_rules_to_footways(gdf_footways)
        gdf_combined = sync_combined_network_with_footways(gdf_combined, gdf_footways)

    footways_path = export_geojson(gdf_footways, processed_bangkok_dir / "bangkok_footways.geojson")
    crossings_path = export_geojson(gdf_crossings, processed_bangkok_dir / "bangkok_crossings.geojson")
    stairs_path = export_geojson(gdf_stairs, processed_bangkok_dir / "bangkok_stairs.geojson")
    barriers_path = export_geojson(gdf_barriers, processed_bangkok_dir / "bangkok_barriers.geojson")
    roads_path = export_geojson(gdf_roads, processed_bangkok_dir / "bangkok_roads_sidewalk_attributes.geojson")
    combined_path = export_geojson(gdf_combined, processed_bangkok_dir / "bangkok_pedestrian_network_combined.geojson")

    return {
        "districts": districts_path,
        "footways": footways_path,
        "crossings": crossings_path,
        "stairs": stairs_path,
        "barriers": barriers_path,
        "roads": roads_path,
        "combined_network": combined_path,
    }


if __name__ == "__main__":
    process_lumphini_osm()
