"""
Pedestrian & Wheeled Network Graph Construction Module.

Builds a topological NetworkX graph in UTM Zone 47N (EPSG:32647) from processed
pedestrian/cycleway/road network layers, splitting ways at shared intermediate
junctions and snapping nearby vertices within a configurable metric tolerance.
Assigns mode-specific traversal weights for:
  1. Standard ambulatory walking ('weight_ambulatory')
  2. Strict wheelchair routing ('weight_wheelchair') — blocks un-ramped stairs,
     narrow (<1.50m) segments, inaccessible barriers, dedicated cycleways, and
     motorways/trunks while distinguishing verified wheelchair infrastructure
     from bicycle/shared-path supporting evidence.
  3. Bicycle routing ('weight_bicycle') — allows dedicated cycleways,
     bike-shared paths, ramp:bicycle=yes stair channels, and non-motorway roads
     while excluding motorways/motorway_links, bicycle=no, and un-ramped stairs.
  4. Optional obstacle-aware weights ('obstacle_severity', 'obstacle_categories',
     'weight_*_avoid_obs') for Traffy Fondue / CV obstruction avoidance.
"""

from __future__ import annotations

from collections import Counter
import logging
from typing import Any, Dict, List, Optional, Tuple

import geopandas as gpd
import networkx as nx
import numpy as np

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

BANGKOK_UTM_CRS = "EPSG:32647"
MIN_WHEELCHAIR_WIDTH_M = 1.50

_MOTORWAY_TYPES = frozenset({"motorway", "motorway_link"})
_TRUNK_TYPES = frozenset({"trunk", "trunk_link"})
_ROAD_CONNECTOR_TYPES = frozenset({
    "road",
    "road_connector",
    "residential",
    "unclassified",
    "service",
    "tertiary",
    "tertiary_link",
    "secondary",
    "secondary_link",
    "primary",
    "primary_link",
    "trunk",
    "trunk_link",
})
_YES_VALUES = frozenset({"yes", "true", "1", "designated", "permissive"})

UNSAFE_WC_ROAD_CONNECTOR_HIGHWAYS = frozenset({
    "motorway",
    "motorway_link",
    "trunk",
    "trunk_link",
    "primary",
    "primary_link",
    "secondary",
    "secondary_link",
    "track",
})
TERTIARY_ROAD_CONNECTOR_HIGHWAYS = frozenset({
    "tertiary",
    "tertiary_link",
})
TERTIARY_ROAD_CONN_WC_PENALTY = 2.5

# Obstacle penalty multipliers (applied when avoid_obstacles=True)
OBS_PENALTY_WHEELCHAIR = 6.0
OBS_PENALTY_BICYCLE = 5.0
OBS_PENALTY_AMBULATORY = 3.0


def _snap_coord(x: float, y: float, grid_size_m: float = 3.0) -> Tuple[int, int]:
    """Quantize metric UTM coordinates to a spatial grid cell ID for topological node snapping."""
    return (int(round(x / grid_size_m)), int(round(y / grid_size_m)))


def _is_yes(val: Any) -> bool:
    if val is None:
        return False
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in _YES_VALUES


def _safe_float(val: Any, default: Optional[float] = None) -> Optional[float]:
    if val is None:
        return default
    try:
        s = str(val).strip()
        if not s or s.lower() in ("none", "nan", "unknown"):
            return default
        num = float(s)
        if np.isnan(num) or not np.isfinite(num):
            return default
        return num
    except (ValueError, TypeError):
        return default


def _extract_obstacle_fields(row: Any) -> Tuple[float, str]:
    """Extract normalized obstacle severity [0..1] and comma-separated categories."""
    sev = _safe_float(row.get("obstacle_severity"), None)
    if sev is None:
        sev = _safe_float(row.get("traffy_severity"), 0.0)
    obs_sev = float(min(1.0, max(0.0, sev or 0.0)))

    cats_raw = row.get("obstacle_categories")
    if cats_raw is None or str(cats_raw).strip().lower() in ("", "none", "nan"):
        cats_raw = row.get("traffy_top_category")
    if isinstance(cats_raw, (list, tuple, set)):
        obs_cats = ",".join(sorted({str(c).strip() for c in cats_raw if str(c).strip()}))
    elif cats_raw is None or str(cats_raw).strip().lower() in ("", "none", "nan"):
        obs_cats = ""
    else:
        obs_cats = str(cats_raw).strip()
    return obs_sev, obs_cats


def _surface_impedance_factor(surface: str, ev_class: str) -> float:
    """Compute wheelchair rolling impedance multiplier based on surface & evidence class."""
    surf = str(surface).lower()
    if surf in ("asphalt", "concrete", "paved"):
        base = 1.00
    elif surf in ("paving_stones", "sett", "wood", "metal"):
        base = 1.08
    elif surf in ("unpaved", "dirt", "gravel", "grass", "ground", "sand", "cobblestone"):
        base = 1.45
    else:
        base = 1.05

    if ev_class == "verified_wheelchair":
        return base * 0.90
    return base


def _bicycle_impedance_factor(
    surface: str,
    net_type: str,
    ev_class: str,
    is_stair_with_bike_ramp: bool,
    is_road_conn: bool,
) -> float:
    """Compute bicycle routing impedance multiplier."""
    if is_stair_with_bike_ramp:
        return 1.80
    surf = str(surface).lower()
    if surf in ("asphalt", "concrete", "paved"):
        base = 1.00
    elif surf in ("paving_stones", "sett", "wood", "metal"):
        base = 1.12
    elif surf in ("unpaved", "dirt", "gravel", "grass", "ground", "sand", "cobblestone"):
        base = 1.35
    else:
        base = 1.05

    if net_type == "cycleway":
        return base * 0.85
    if ev_class == "bicycle_shared_evidence":
        return base * 0.95
    if is_road_conn:
        return base * 1.05
    return base


def build_pedestrian_graph(
    gdf_combined: gpd.GeoDataFrame,
    snap_tolerance_m: float = 3.0,
) -> nx.Graph:
    """
    Construct an undirected topological NetworkX graph from the combined pedestrian
    network GeoDataFrame, splitting LineStrings at all shared intermediate junctions
    so intersecting walkways, crossings, and stairs form a connected graph.
    """
    G = nx.Graph()
    if gdf_combined.empty:
        return G

    gdf_wgs = gdf_combined.to_crs("EPSG:4326")
    gdf_utm = gdf_combined.to_crs(BANGKOK_UTM_CRS)

    # First pass: count snapped vertex occurrences across all ways to identify intermediate junctions
    vertex_counts: Counter[Tuple[int, int]] = Counter()
    way_snapped_Lists: Dict[Any, List[Tuple[int, int]]] = {}

    for idx, row_utm in gdf_utm.iterrows():
        geom_utm = row_utm.geometry
        if geom_utm is None or geom_utm.is_empty or geom_utm.geom_type != "LineString":
            continue
        coords_utm = list(geom_utm.coords)
        if len(coords_utm) < 2:
            continue
        snapped = [_snap_coord(pt[0], pt[1], snap_tolerance_m) for pt in coords_utm]
        way_snapped_Lists[idx] = snapped
        # Endpoints are always nodes; intermediate vertices visited >=2 times across ways are junctions
        vertex_counts[snapped[0]] += 2
        vertex_counts[snapped[-1]] += 2
        for k in set(snapped[1:-1]):
            vertex_counts[k] += 1

    # Second pass: split ways at junction vertices and add topological sub-segments
    for idx, snapped in way_snapped_Lists.items():
        row_utm = gdf_utm.loc[idx]
        coords_utm = list(row_utm.geometry.coords)
        coords_wgs = list(gdf_wgs.loc[idx].geometry.coords)

        net_type = str(row_utm.get("network_type", "footway"))
        highway = str(row_utm.get("highway", "") or "").strip().lower()
        if highway in ("none", "nan"):
            highway = ""
        name = str(row_utm.get("name_en") or row_utm.get("name") or "").strip()
        if name.lower() in ("none", "nan"):
            name = ""
        acc_status = str(row_utm.get("accessible_status", "walkable"))
        ev_class = str(row_utm.get("accessibility_evidence_class", "walkable_unverified"))
        surface = str(row_utm.get("surface", "unknown"))
        bicycle = str(row_utm.get("bicycle", "unknown")).strip().lower()
        feat_id = str(row_utm.get("feature_id", f"edge_{idx}"))
        width_m = _safe_float(row_utm.get("width_m"), None)
        obs_sev, obs_cats = _extract_obstacle_fields(row_utm)

        net_lower = net_type.lower()
        is_motorway = highway in _MOTORWAY_TYPES or net_lower in _MOTORWAY_TYPES
        is_trunk = highway in _TRUNK_TYPES or net_lower in _TRUNK_TYPES
        is_stair_geom = net_lower == "stairs" or highway == "steps" or acc_status == "barrier_stairs"
        is_barrier_stair = is_stair_geom and ev_class != "verified_wheelchair"
        is_too_narrow = width_m is not None and width_m < MIN_WHEELCHAIR_WIDTH_M
        is_inaccessible = ev_class == "inaccessible" or str(acc_status).lower() == "barrier_narrow"
        is_dedicated_cycleway = net_lower == "cycleway" or highway == "cycleway"
        is_road_conn = (
            bool(row_utm.get("is_road_connector", False))
            or net_lower in _ROAD_CONNECTOR_TYPES
            or highway in _ROAD_CONNECTOR_TYPES
        )
        has_curb_ramp = bool(row_utm.get("has_curb_ramp", False)) or net_lower in ("pedestrian_mall", "living_street")
        has_bike_ramp = _is_yes(row_utm.get("ramp_bicycle")) or _is_yes(row_utm.get("ramp:bicycle"))

        hw_norm = highway or net_lower
        is_unsafe_wc_road_conn = is_road_conn and (hw_norm in UNSAFE_WC_ROAD_CONNECTOR_HIGHWAYS)
        wheelchair_traversable = not (
            is_barrier_stair
            or is_too_narrow
            or is_inaccessible
            or is_dedicated_cycleway
            or is_motorway
            or is_trunk
            or is_unsafe_wc_road_conn
        )
        bicycle_forbidden = bicycle in ("no", "dismount")
        is_unramped_non_bike_stair = is_stair_geom and not has_bike_ramp and ev_class != "verified_wheelchair"
        bicycle_traversable = not (is_motorway or bicycle_forbidden or is_unramped_non_bike_stair)

        imp_factor = _surface_impedance_factor(surface, ev_class)
        if has_curb_ramp and ev_class != "verified_wheelchair" and not is_dedicated_cycleway:
            imp_factor = imp_factor * 0.95
        if is_road_conn and hw_norm in TERTIARY_ROAD_CONNECTOR_HIGHWAYS:
            imp_factor = imp_factor * TERTIARY_ROAD_CONN_WC_PENALTY

        bike_imp_factor = _bicycle_impedance_factor(
            surface=surface,
            net_type=net_lower,
            ev_class=ev_class,
            is_stair_with_bike_ramp=(is_stair_geom and has_bike_ramp),
            is_road_conn=is_road_conn,
        )

        # Determine split indices (start, any intermediate junction with count >= 2, end)
        split_indices = [0]
        for i in range(1, len(snapped) - 1):
            if vertex_counts[snapped[i]] >= 2 and snapped[i] != snapped[split_indices[-1]]:
                split_indices.append(i)
        if split_indices[-1] != len(snapped) - 1:
            split_indices.append(len(snapped) - 1)

        for s_idx in range(len(split_indices) - 1):
            i0, i1 = split_indices[s_idx], split_indices[s_idx + 1]
            u_key, v_key = snapped[i0], snapped[i1]
            if u_key == v_key:
                continue

            for node_key, (ux, uy), (wlon, wlat) in (
                (u_key, coords_utm[i0], coords_wgs[i0]),
                (v_key, coords_utm[i1], coords_wgs[i1]),
            ):
                if node_key not in G:
                    G.add_node(node_key, x=float(ux), y=float(uy), lon=float(wlon), lat=float(wlat))

            sub_utm = coords_utm[i0 : i1 + 1]
            sub_wgs = coords_wgs[i0 : i1 + 1]
            seg_len_m = float(
                sum(
                    np.hypot(sub_utm[k + 1][0] - sub_utm[k][0], sub_utm[k + 1][1] - sub_utm[k][1])
                    for k in range(len(sub_utm) - 1)
                )
            )
            if seg_len_m <= 0.05:
                continue

            w_amb = seg_len_m * (1.25 if net_lower == "stairs" or highway == "steps" else 1.0)
            w_wc = seg_len_m * imp_factor if wheelchair_traversable else None
            w_bike = seg_len_m * bike_imp_factor if bicycle_traversable else None

            w_amb_obs = w_amb * (1.0 + OBS_PENALTY_AMBULATORY * obs_sev)
            w_wc_obs = w_wc * (1.0 + OBS_PENALTY_WHEELCHAIR * obs_sev) if w_wc is not None else None
            w_bike_obs = w_bike * (1.0 + OBS_PENALTY_BICYCLE * obs_sev) if w_bike is not None else None

            if G.has_edge(u_key, v_key):
                existing = G[u_key][v_key]
                if existing.get("wheelchair_traversable", False) and not wheelchair_traversable:
                    continue
                if wheelchair_traversable and not existing.get("wheelchair_traversable", False):
                    pass
                elif existing.get("bicycle_traversable", False) and not bicycle_traversable:
                    continue
                elif bicycle_traversable and not existing.get("bicycle_traversable", False):
                    pass
                elif existing["length_m"] <= seg_len_m:
                    continue

            G.add_edge(
                u_key,
                v_key,
                feature_id=feat_id,
                name=name,
                highway=highway or net_lower,
                length_m=round(seg_len_m, 2),
                network_type=net_type,
                accessible_status=acc_status,
                accessibility_evidence_class=ev_class,
                bicycle=bicycle,
                surface=surface,
                width_m=width_m,
                has_curb_ramp=has_curb_ramp,
                ramp_bicycle=has_bike_ramp,
                is_stair=is_stair_geom,
                is_road_connector=is_road_conn,
                obstacle_severity=round(obs_sev, 4),
                obstacle_categories=obs_cats,
                wheelchair_traversable=wheelchair_traversable,
                bicycle_traversable=bicycle_traversable,
                weight_ambulatory=round(w_amb, 2),
                weight_wheelchair=round(w_wc, 2) if w_wc is not None else None,
                weight_bicycle=round(w_bike, 2) if w_bike is not None else None,
                weight_ambulatory_avoid_obs=round(w_amb_obs, 2),
                weight_wheelchair_avoid_obs=round(w_wc_obs, 2) if w_wc_obs is not None else None,
                weight_bicycle_avoid_obs=round(w_bike_obs, 2) if w_bike_obs is not None else None,
                coords_latlon=[(float(pt[1]), float(pt[0])) for pt in sub_wgs],
            )

    logger.info(
        "Built pedestrian graph: %d nodes, %d edges (%.2f km total)",
        G.number_of_nodes(),
        G.number_of_edges(),
        sum(d["length_m"] for _, _, d in G.edges(data=True)) / 1000.0,
    )
    return G


def build_wheelchair_subgraph(G: nx.Graph) -> nx.Graph:
    """Return a subgraph containing only wheelchair-traversable edges."""
    valid_edges = [
        (u, v)
        for u, v, d in G.edges(data=True)
        if d.get("wheelchair_traversable", False) and d.get("weight_wheelchair") is not None
    ]
    return G.edge_subgraph(valid_edges).copy()


def build_bicycle_subgraph(G: nx.Graph) -> nx.Graph:
    """Return a subgraph containing only bicycle-traversable edges."""
    valid_edges = [
        (u, v)
        for u, v, d in G.edges(data=True)
        if d.get("bicycle_traversable", False) and d.get("weight_bicycle") is not None
    ]
    return G.edge_subgraph(valid_edges).copy()
