"""
Wheelchair-Accessible vs. Ambulatory Pedestrian Routing Module.

Implements shortest-path routing across the pedestrian network, comparing
standard ambulatory paths (which may traverse stairs/overpasses) against
barrier-free wheelchair paths (which strictly avoid un-ramped stairs and
prefer verified wheelchair and shared bicycle-pedestrian corridors).
"""

from __future__ import annotations

import threading
from typing import Any, Dict, List, Optional, Tuple

import networkx as nx
import numpy as np
import pandas as pd
from pyproj import Transformer

from src.network.build_graph import BANGKOK_UTM_CRS, build_bicycle_subgraph, build_wheelchair_subgraph

_THREAD_LOCAL = threading.local()


def _get_utm_transformer() -> Transformer:
    """Return a per-thread pyproj Transformer for safe concurrent routing."""
    t = getattr(_THREAD_LOCAL, "to_utm", None)
    if t is None:
        t = Transformer.from_crs("EPSG:4326", BANGKOK_UTM_CRS, always_xy=True)
        _THREAD_LOCAL.to_utm = t
    return t


# Curated real-world Origin-Destination benchmark pairs in Lumphini / Pathum Wan
BENCHMARK_OD_PAIRS: List[Dict[str, Any]] = [
    {
        "od_id": "OD_01",
        "name": "Lumphini Park Southwest (Sala Daeng Gate) -> Northeast Gate (Sarasin)",
        "origin_latlon": (13.7289, 100.5396),
        "dest_latlon": (13.7336, 100.5439),
    },
    {
        "od_id": "OD_02",
        "name": "Lumphini Park West (Ratchadamri Gate) -> Southeast Gate (Rama IV)",
        "origin_latlon": (13.7324, 100.5391),
        "dest_latlon": (13.7286, 100.5438),
    },
    {
        "od_id": "OD_03",
        "name": "Chidlom / Phloen Chit Skywalk Transition (Stair Shortcut vs. Ground Bypass)",
        "origin_latlon": (13.7441449, 100.5421288),
        "dest_latlon": (13.7441894, 100.5418950),
    },
    {
        "od_id": "OD_04",
        "name": "Ratchadamri / Lumphini West Step Transition (Stairs vs. Barrier-Free Bypass)",
        "origin_latlon": (13.7336697, 100.5384508),
        "dest_latlon": (13.7337770, 100.5384918),
    },
    {
        "od_id": "OD_05",
        "name": "Rama IV Southeast Overpass (Footbridge Stairs vs. At-Grade Wheelchair Detour)",
        "origin_latlon": (13.7235856, 100.5504479),
        "dest_latlon": (13.7236196, 100.5504202),
    },
]

# Citywide Bangkok Corridors (Evaluated on Full 50-District Graph)
CITYWIDE_CORRIDOR_OD_PAIRS: List[Dict[str, Any]] = [
    {
        "od_id": "OD_06",
        "name": "Bang Wa (Phasi Charoen) -> Tha Phra / Wongwian Yai Walking Corridor",
        "origin_latlon": (13.7208, 100.4578),
        "dest_latlon": (13.7222, 100.4932),
    },
    {
        "od_id": "OD_07",
        "name": "Hua Lamphong Station -> Sam Yan -> Lumphini Park (Rama IV Corridor)",
        "origin_latlon": (13.7392, 100.5167),
        "dest_latlon": (13.7289, 100.5396),
    },
]


def find_nearest_node(
    G: nx.Graph,
    lat: float,
    lon: float,
    candidate_nodes: Optional[set] = None,
    exclude_node: Optional[Any] = None,
) -> Tuple[Any, float]:
    """Find the graph node closest in Euclidean UTM meters to (lat, lon)."""
    if G.number_of_nodes() == 0:
        raise ValueError("Graph is empty.")

    qx, qy = _get_utm_transformer().transform(lon, lat)
    best_node = None
    best_dist_sq = float("inf")

    nodes_iter = candidate_nodes if candidate_nodes is not None else G.nodes()
    G_nodes = G.nodes
    for n in nodes_iter:
        if n == exclude_node:
            continue
        nd = G_nodes[n]
        dx = nd["x"] - qx
        dy = nd["y"] - qy
        dist_sq = dx * dx + dy * dy
        if dist_sq < best_dist_sq:
            best_dist_sq = dist_sq
            best_node = n

    return best_node, round(float(np.sqrt(best_dist_sq)), 2)


def _extract_path_summary(G: nx.Graph, node_path: List[Any]) -> Dict[str, Any]:
    """Aggregate distance, stair count, evidence classes, obstacles, and coordinates along a node sequence."""
    total_m = 0.0
    stairs_count = 0
    obs_exposure_count = 0
    evidence_m: Dict[str, float] = {
        "verified_wheelchair": 0.0,
        "bicycle_shared_evidence": 0.0,
        "walkable_unverified": 0.0,
        "inaccessible": 0.0,
        "barrier_stairs": 0.0,
    }
    coords_segments: List[List[Tuple[float, float]]] = []

    for i in range(len(node_path) - 1):
        u, v = node_path[i], node_path[i + 1]
        edata = G[u][v]
        seg_m = float(edata.get("length_m", 0.0))
        total_m += seg_m
        if edata.get("network_type") == "stairs" or edata.get("is_stair"):
            stairs_count += 1
        if float(edata.get("obstacle_severity", 0.0) or 0.0) > 0:
            obs_exposure_count += 1
        ev = str(edata.get("accessibility_evidence_class", "walkable_unverified"))
        evidence_m[ev] = evidence_m.get(ev, 0.0) + seg_m
        if "coords_latlon" in edata:
            coords_segments.append(edata["coords_latlon"])

    return {
        "distance_m": round(total_m, 2),
        "edge_count": max(len(node_path) - 1, 0),
        "stairs_traversed": stairs_count,
        "verified_wheelchair_m": round(evidence_m.get("verified_wheelchair", 0.0), 2),
        "bicycle_shared_m": round(evidence_m.get("bicycle_shared_evidence", 0.0), 2),
        "walkable_unverified_m": round(evidence_m.get("walkable_unverified", 0.0), 2),
        "inaccessible_m": round(evidence_m.get("inaccessible", 0.0), 2),
        "barrier_stairs_m": round(evidence_m.get("barrier_stairs", 0.0), 2),
        "obstacle_exposure_count": obs_exposure_count,
        "coords_segments": coords_segments,
    }


def _find_best_connected_pair(
    G: nx.Graph,
    origin_latlon: Tuple[float, float],
    dest_latlon: Tuple[float, float],
) -> Tuple[Any, Any, float, float]:
    """
    Find the closest origin node u and destination node v that belong to the
    same connected component (with u != v) to evaluate corridor paths.
    """
    best_pair = (None, None, float("inf"), float("inf"))
    best_score = float("inf")

    for comp in nx.connected_components(G):
        if len(comp) < 2:
            continue
        u, d_u = find_nearest_node(G, origin_latlon[0], origin_latlon[1], comp)
        if d_u >= best_score:
            continue
        v, d_v = find_nearest_node(G, dest_latlon[0], dest_latlon[1], comp, exclude_node=u)
        if d_u + d_v < best_score:
            best_score = d_u + d_v
            best_pair = (u, v, d_u, d_v)

    return best_pair


def _resolve_weight_attr(graph: nx.Graph, base_attr: str, avoid_obstacles: bool) -> str:
    if avoid_obstacles:
        obs_attr = f"{base_attr}_avoid_obs"
        for _, _, d in graph.edges(data=True):
            if obs_attr in d and d[obs_attr] is not None:
                return obs_attr
            break
    return base_attr


def compute_accessible_route(
    G: nx.Graph,
    origin_latlon: Tuple[float, float],
    dest_latlon: Tuple[float, float],
    G_wc: Optional[nx.Graph] = None,
    max_wc_fallback_extra_snap_m: float = 20.0,
    avoid_obstacles: bool = False,
    include_bicycle: bool = False,
    G_bike: Optional[nx.Graph] = None,
) -> Dict[str, Any]:
    """
    Compute and compare the shortest ambulatory route and the barrier-free
    wheelchair route (and optionally bicycle route) between origin_latlon and
    dest_latlon. When avoid_obstacles=True, uses obstacle-penalized edge weights.
    """
    if G.number_of_edges() == 0:
        res_empty: Dict[str, Any] = {"reachable_ambulatory": False, "reachable_wheelchair": False}
        if include_bicycle:
            res_empty["reachable_bicycle"] = False
            res_empty["bicycle"] = None
        return res_empty

    if G_wc is None:
        G_wc = build_wheelchair_subgraph(G)

    amb_weight = _resolve_weight_attr(G, "weight_ambulatory", avoid_obstacles)
    wc_weight = _resolve_weight_attr(G_wc, "weight_wheelchair", avoid_obstacles) if G_wc.number_of_edges() > 0 else "weight_wheelchair"

    u_amb, v_amb, u_dist, v_dist = _find_best_connected_pair(G, origin_latlon, dest_latlon)
    amb_result: Optional[Dict[str, Any]] = None
    if u_amb is not None and v_amb is not None and nx.has_path(G, u_amb, v_amb):
        amb_path = nx.shortest_path(G, u_amb, v_amb, weight=amb_weight)
        amb_result = _extract_path_summary(G, amb_path)

    wc_result: Optional[Dict[str, Any]] = None
    if G_wc.number_of_edges() > 0:
        # First check if the exact same nodes u_amb and v_amb are connected in G_wc
        if u_amb in G_wc and v_amb in G_wc and nx.has_path(G_wc, u_amb, v_amb):
            wc_path = nx.shortest_path(G_wc, u_amb, v_amb, weight=wc_weight)
            wc_result = _extract_path_summary(G_wc, wc_path)
        else:
            u_wc, v_wc, wc_u_dist, wc_v_dist = _find_best_connected_pair(G_wc, origin_latlon, dest_latlon)
            if (
                u_wc is not None
                and v_wc is not None
                and max(wc_u_dist - u_dist, wc_v_dist - v_dist) <= max_wc_fallback_extra_snap_m
                and nx.has_path(G_wc, u_wc, v_wc)
            ):
                wc_path = nx.shortest_path(G_wc, u_wc, v_wc, weight=wc_weight)
                wc_result = _extract_path_summary(G_wc, wc_path)

    amb_m = amb_result["distance_m"] if amb_result else None
    wc_m = wc_result["distance_m"] if wc_result else None

    if amb_m and wc_m and amb_m > 0:
        detour_ratio = round(wc_m / amb_m, 3)
        detour_extra_m = round(wc_m - amb_m, 2)
    else:
        detour_ratio = None
        detour_extra_m = None

    result: Dict[str, Any] = {
        "origin_latlon": origin_latlon,
        "dest_latlon": dest_latlon,
        "snap_distance_origin_m": u_dist,
        "snap_distance_dest_m": v_dist,
        "reachable_ambulatory": amb_result is not None,
        "reachable_wheelchair": wc_result is not None,
        "ambulatory": amb_result,
        "wheelchair": wc_result,
        "detour_ratio": detour_ratio,
        "detour_extra_m": detour_extra_m,
        "stairs_avoided": (amb_result["stairs_traversed"] if amb_result else 0)
        - (wc_result["stairs_traversed"] if wc_result else 0),
    }

    if include_bicycle:
        if G_bike is None:
            G_bike = build_bicycle_subgraph(G)
        bike_result: Optional[Dict[str, Any]] = None
        if G_bike.number_of_edges() > 0:
            bike_weight = _resolve_weight_attr(G_bike, "weight_bicycle", avoid_obstacles)
            if u_amb in G_bike and v_amb in G_bike and nx.has_path(G_bike, u_amb, v_amb):
                bike_path = nx.shortest_path(G_bike, u_amb, v_amb, weight=bike_weight)
                bike_result = _extract_path_summary(G_bike, bike_path)
            else:
                u_bk, v_bk, bk_u_dist, bk_v_dist = _find_best_connected_pair(G_bike, origin_latlon, dest_latlon)
                if (
                    u_bk is not None
                    and v_bk is not None
                    and max(bk_u_dist - u_dist, bk_v_dist - v_dist) <= max_wc_fallback_extra_snap_m
                    and nx.has_path(G_bike, u_bk, v_bk)
                ):
                    bike_path = nx.shortest_path(G_bike, u_bk, v_bk, weight=bike_weight)
                    bike_result = _extract_path_summary(G_bike, bike_path)
        result["reachable_bicycle"] = bike_result is not None
        result["bicycle"] = bike_result

    return result


def evaluate_od_routing_suite(
    G: nx.Graph,
    od_pairs: Optional[List[Dict[str, Any]]] = None,
) -> pd.DataFrame:
    """Evaluate a suite of Origin-Destination pairs and return a summary DataFrame."""
    pairs = od_pairs or BENCHMARK_OD_PAIRS
    rows = []
    for item in pairs:
        res = compute_accessible_route(G, item["origin_latlon"], item["dest_latlon"])
        amb = res.get("ambulatory") or {}
        wc = res.get("wheelchair") or {}
        rows.append({
            "od_id": item["od_id"],
            "route_name": item["name"],
            "reachable_ambulatory": res["reachable_ambulatory"],
            "reachable_wheelchair": res["reachable_wheelchair"],
            "ambulatory_distance_m": amb.get("distance_m", 0.0),
            "wheelchair_distance_m": wc.get("distance_m", 0.0),
            "detour_ratio": res.get("detour_ratio"),
            "detour_extra_m": res.get("detour_extra_m"),
            "ambulatory_stairs": amb.get("stairs_traversed", 0),
            "wheelchair_stairs": wc.get("stairs_traversed", 0),
            "wheelchair_verified_m": wc.get("verified_wheelchair_m", 0.0),
            "wheelchair_bike_shared_m": wc.get("bicycle_shared_m", 0.0),
        })
    return pd.DataFrame(rows)
