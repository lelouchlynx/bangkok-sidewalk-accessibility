"""
Pedestrian & Wheeled Network Graph Construction Module.

Builds a topological NetworkX graph in UTM Zone 47N (EPSG:32647) from processed
pedestrian/cycleway network layers, splitting ways at shared intermediate
junctions and snapping nearby vertices within a configurable metric tolerance.
Assigns mode-specific traversal weights for:
  1. Standard ambulatory walking ('weight_ambulatory')
  2. Strict wheelchair routing ('weight_wheelchair') — blocks un-ramped stairs
     and narrow (<1.50m) segments while distinguishing verified wheelchair
     infrastructure from bicycle/shared-path supporting evidence.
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


def _snap_coord(x: float, y: float, grid_size_m: float = 3.0) -> Tuple[int, int]:
    """Quantize metric UTM coordinates to a spatial grid cell ID for topological node snapping."""
    return (int(round(x / grid_size_m)), int(round(y / grid_size_m)))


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
        acc_status = str(row_utm.get("accessible_status", "walkable"))
        ev_class = str(row_utm.get("accessibility_evidence_class", "walkable_unverified"))
        surface = str(row_utm.get("surface", "unknown"))
        bicycle = str(row_utm.get("bicycle", "unknown"))
        feat_id = str(row_utm.get("feature_id", f"edge_{idx}"))

        raw_width = row_utm.get("width_m")
        try:
            width_m: Optional[float] = (
                float(raw_width)
                if raw_width is not None and str(raw_width) != "None" and not np.isnan(float(raw_width))
                else None
            )
        except (ValueError, TypeError):
            width_m = None

        is_barrier_stair = (net_type == "stairs" or acc_status == "barrier_stairs") and ev_class != "verified_wheelchair"
        is_too_narrow = width_m is not None and width_m < MIN_WHEELCHAIR_WIDTH_M
        is_inaccessible = ev_class == "inaccessible" or str(acc_status).lower() == "barrier_narrow"
        is_dedicated_cycleway = net_type == "cycleway"
        has_curb_ramp = bool(row_utm.get("has_curb_ramp", False)) or net_type in ("pedestrian_mall", "living_street")
        wheelchair_traversable = not (is_barrier_stair or is_too_narrow or is_inaccessible or is_dedicated_cycleway)
        imp_factor = _surface_impedance_factor(surface, ev_class)
        if has_curb_ramp and ev_class != "verified_wheelchair" and not is_dedicated_cycleway:
            imp_factor = imp_factor * 0.95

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

            w_amb = seg_len_m * (1.25 if net_type == "stairs" else 1.0)
            w_wc = seg_len_m * imp_factor if wheelchair_traversable else None

            if G.has_edge(u_key, v_key):
                existing = G[u_key][v_key]
                if existing.get("wheelchair_traversable", False) and not wheelchair_traversable:
                    continue
                if wheelchair_traversable and not existing.get("wheelchair_traversable", False):
                    pass
                elif existing["length_m"] <= seg_len_m:
                    continue

            G.add_edge(
                u_key,
                v_key,
                feature_id=feat_id,
                length_m=round(seg_len_m, 2),
                network_type=net_type,
                accessible_status=acc_status,
                accessibility_evidence_class=ev_class,
                bicycle=bicycle,
                surface=surface,
                width_m=width_m,
                has_curb_ramp=has_curb_ramp,
                wheelchair_traversable=wheelchair_traversable,
                weight_ambulatory=round(w_amb, 2),
                weight_wheelchair=round(w_wc, 2) if w_wc is not None else None,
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
